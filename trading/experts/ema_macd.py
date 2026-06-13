from django.conf import settings
import pandas_ta as pta
import pandas as pd
from datetime import datetime, time, timezone
import pytz
from decimal import *
from trading.experts.base import MAModes, PriceType, Timeframe, DataframeColumns, CheckDeadline, TrendDirection
from trading.experts.base import BarsCounter
from trading.models import Position, PositionType
from core.models import UserExchange, CoinPair
from core.common import bybit
from core.redis import redis_global as redis_server

import logging
logger = logging.getLogger(__name__)


class Expert:
    """Логика для робота EMA+MACD"""
    def __init__(self,
                 symbol: str,
                 exchange: UserExchange,
                 timeframe: str = 'D',
                 simulate_mode: bool = False,
                 quotes: pd.DataFrame = None,
                 quotes_macd: pd.DataFrame = None):
        """
        Первичная инициализация эксперта
        :param symbol: Символ (торговая пара), на которой будет работать эксперт, в формате BTC/USDT
        :param exchange: Биржа, на которой будут совершаться сделки и откуда будем брать котировки для индикаторов
        :param timeframe: Основной таймфрейм, на котором будет работать эксперт
        :param simulate_mode: Режим симуляции, для тестирования советника. В этом режиме необходимо сразу же передать
        в него массив котировок, на которых будет строиться симуляция
        """

        # region ========== Базовые параметры. Проверка. ==========
        if len(symbol) <= 0:
            raise Exception("Не передан символ")

        if exchange is None or type(exchange) != UserExchange:
            raise Exception("Не передана биржа")

        if exchange.name != settings.EXCHANGE_BYBIT:
            raise Exception("Работа советника поддерживается только с биржей bybit")

        if len(timeframe) <= 0:
            raise Exception("Не передан timeframe")

        self.symbol = symbol.upper()
        self.coin_pair = CoinPair.get_coin_pair(self.symbol)
        self.exchange = exchange
        self.timeframe = timeframe
        self.simulate_mode = simulate_mode
        self.quotes = None
        """Массив с котировками. Если не задать сразу -  необходимый минимум будет считан с биржи"""
        self.quotes_macd = None
        """Массив с котировками для macd. Если не задать сразу -  необходимый минимум будет считан с биржи"""

        if simulate_mode is True:
            if quotes is None or quotes_macd is None:
                raise Exception("В режиме симуляции обязательно нужно сразу передать готовые датасеты с котировками")
            self.quotes = quotes
            """Массив с котировками. Если не задать сразу -  необходимый минимум будет считан с биржи"""
            self.quotes_macd = quotes_macd
            """Массив с котировками для macd. Если не задать сразу -  необходимый минимум будет считан с биржи"""

        # endregion

        # region ========== Настраиваемые параметры эксперта ==========
        self.TRADE_LONG: bool = True
        """Торговать LONG (покупки): эксперту разрешено работать с лонгами"""

        self.TRADE_SHORT: bool = True
        """Торговать SHORT (продажи): эксперту разрешено работать с шортами"""

        self.MA_APPLIED_PRICE: str = PriceType.CLOSE
        """цена, по которой рассчитывается MA"""

        self.MA_PERIOD: int = 8
        """период MA"""

        self.MA_METHOD: str = MAModes.EMA
        """метод расчета MA"""

        self.MA_EQUAL_DEVIATION_PRC: float = 0.05
        """Порог отклонения значений MA друг от друга при сравнении, в %, 
        если меньше - считаем что изменений нет, мы во флете"""

        self.MACD_EQUAL_DEVIATION_VAL: float = 2.0
        """Порог отклонения значений MACD vs SIGNAL lines друг от друга при сравнении, 
        если меньше - считаем что изменений нет"""

        self.MACD_EQUAL_DEVIATION_PRC: float = 0.2
        """Порог отклонения значений MACD vs SIGNAL lines друг от друга при сравнении в % от текущей котировки, 
        если меньше - считаем что изменений нет"""

        self.MACD_FAST_EMA_PERIOD: int = 12
        """Период быстрой средней MACD"""

        self.MACD_SLOW_EMA_PERIOD: int = 26
        """Период медленной средней MACD"""

        self.MACD_SMA_PERIOD: int = 9
        """Период сигнальной линии MACD"""

        self.MACD_TIMEFRAME: str = self.timeframe
        """Таймфрейм, на котором строится MACD"""

        self.USE_ICHIMOKU_SS: bool = False

        self.SHORT_OPEN_STARTLINE: time = time(0, 0)
        """Время, с которого можно открывать сделки Short (00:00 или пусто - без ограничений)"""

        self.SHORT_OPEN_DEADLINE: time = time(0, 0)
        """Предельное время, до которого можно открывать сделки Short (00:00 или пусто - без ограничений)"""

        self.SHORT_HOLD_DEADLINE: time = time(0, 0)
        """Предельное время, до которого можно держать сделки Short (00:00 или пусто  - без ограничений)"""

        self.LONG_OPEN_DEADLINE: time = time(0, 0)
        """Предельное время, до которого можно открывать сделки Long (00:00 или пусто  - без ограничений)"""

        self.LONG_HOLD_DEADLINE: time = time(0, 0)
        """Предельное время, до которого можно держать сделки Long (00:00 или пусто - без ограничений)"""

        self.BARS_TO_DECIDE_IN: int = 1
        """Количество баров по MA для входа в позицию"""

        self.BARS_TO_DECIDE_OUT: int = 1
        """Количество баров по MA для выхода из позиции"""

        self.BARS_WAIT_AFTER_DEAL: int = 1
        """Количество баров ожидания между сделками"""

        self.RESET_BUY_ON_NEW_DAY_L: bool = True
        """Сбрасывать в 0 iSignalLong при смене дня"""

        self.RESET_BUY_ON_NEW_DAY_S: bool = True
        """Сбрасывать в 0 iSignalShort при смене дня"""

        self.SKIP_BARS_ON_NEW_DAY: int = 0
        """Количество свечей, которые нужно пропустить в начале нового дня"""

        self.CROSS_BARS_COUNT: int = 1
        """Ichimoku: Кол-во баров для определения Golden/Dead Cross"""

        self.TREND_BARS_COUNT: int = 3
        """Ichimoku: Кол-во баров для определения тренда"""

        self.DEVIATION_PERCENT: int = 5
        """Ichimoku: Процент, задающий допустимое отклонение от уровня (тренда)"""

        self.USE_ICHIMOKU_SS: bool = False
        """SSA&SSB Ichimoku для поиска флетов"""

        self.USE_ICHIMOKU_TS_KS: bool = False
        """Tenkan&Kijun Ichimoku для поиска флетов"""

        self.USE_ICHIMOKU_GDC: bool = False
        """Golden&DeadCross Ichimoku для доп точек выхода"""

        self.FEE_RATE_PRC: float = 0.06
        """"Ставка комиссии в % (используется в режиме симуляции)"""

        self.TRADE_VALUE_PCT: float = 100
        """ Процент от депозита, используемый для открытия позиций"""

        self.TRADE_VALUE_BASE_COIN: float = 0.1
        """ Фиксированная сумма в базовой монете, используемая для открытия позиции"""

        self.TRADE_VALUE_QUOTE_COIN: float = 100
        """ Фиксированная сумма в котируемой монете, используемая для открытия позиции"""

        self.STOP_LOSS_PCT: float = 1.0
        """Уровень stop_loss (% от цены открытия позиции)"""

        self.TAKE_PROFIT_1_PCT: float = 0.5
        """Уровень 1-го take_profut-а (% от цены открытия позиции)"""

        self.USE_TRAILING_STOP = False
        """Использовать Trailing Stop"""

        # endregion

        # region ===== Вспомогательные переменные =====
        self.initialized = False
        """Флаг того, что первичная инициализация была успешно пройдена"""
        self.ema_prev_value = None
        """Значение ema, определенное на предыдущем шаге"""
        self.ema_prev_value_2 = None
        """Значение ema, определенное на пред-предыдущем шаге"""
        self.ema_prev_trend = None
        """Тренд по ema, определенный на предыдущем шаге"""
        self.have_long = False
        """Если True - есть текущая открытая длинная позиция"""
        self.have_short = False
        """Если True - есть текущая открытая короткая позиция"""
        self.signal_long = 0
        """Количество непрерывных баров, на которых сработали условия Long"""
        self.signal_short = 0
        """Количество непрерывных баров, на которых сработали условия Short"""

        self.pnl_total: Decimal = Decimal(0)
        self.deals_total: int = 0
        self.deals_profit: int = 0
        self.deals_loss: int = 0
        self.volume_total = Decimal(0)
        self.counter_after_close_position = BarsCounter()

        self.position = None
        """Позиция, открытая экспертом."""

        # endregion

    def __check_init(self):
        """Первичная настройка эксперта"""
        if self.initialized is True:
            return

        required_history_bars = max(self.MA_PERIOD,
                                    self.MACD_FAST_EMA_PERIOD,
                                    self.MACD_SLOW_EMA_PERIOD,
                                    self.MACD_SMA_PERIOD) * 2

        self.symbol = self.symbol.replace("/", "")

        if self.simulate_mode is False:
            self.quotes = bybit.get_quotes_history(self.symbol, self.timeframe, required_history_bars + 1)
            self.quotes_macd = bybit.get_quotes_history(self.symbol, self.MACD_TIMEFRAME, required_history_bars + 1)
        #     self.quotes = pd.DataFrame(columns=['DateTime', 'Open', 'High', 'Low', 'Close', 'Volume'])
        #     self.quotes.set_index('DateTime')
        else:
            if not {DataframeColumns.OPEN, DataframeColumns.HIGH, DataframeColumns.VOLUME,
                    DataframeColumns.LOW, DataframeColumns.CLOSE}.issubset(self.quotes.columns):
                err_str = f"Датафрейм с котировками не содержит нужные колонки: " \
                          f"{DataframeColumns.cols}"
                raise Exception(err_str)

        df_size_main = len(self.quotes)
        if df_size_main < required_history_bars:
            raise Exception("Размера датафрейма с котировками недостаточно для начала работы эксперта")
        df_size_macd = len(self.quotes_macd)
        if df_size_macd < required_history_bars:
            raise Exception("Размера датафрейма с котировками для macd недостаточно для начала работы эксперта")
        rows_to_del = df_size_main - required_history_bars - 1

        if self.simulate_mode is False and rows_to_del > 0:
            # удаляем первые rows_to_del строк
            self.quotes = self.quotes.drop(self.quotes.index[range(rows_to_del)])
            self.quotes_macd = self.quotes_macd.drop(self.quotes_macd.index[range(rows_to_del)])

        # Формируем имена колонок у индикатора. Взято из кода индикатора.
        # Если потом что-то изменится - нужно будет править.
        _props = f"_{self.MACD_FAST_EMA_PERIOD}_{self.MACD_SLOW_EMA_PERIOD}_{self.MACD_SMA_PERIOD}"
        self.macd_col_name = f"MACD{_props}"
        self.macd_histogram_col_name = f"MACDh{_props}"
        self.macd_signalma_col_name = f"MACDs{_props}"

        # Пробный расчет индикаторов, чтобы проверить наличие столбцов
        self.__calculate_indicators()
        cols = {self.macd_col_name, self.macd_histogram_col_name, self.macd_signalma_col_name}
        if not cols.issubset(self.df_macd.columns):
            err_str = f"Датафрейм с macd не содержит определенные автоматом колонки: " \
                      f"{cols}"
            raise Exception(err_str)

        self.initialized = True


    def simulate(self):
        if self.simulate_mode is False:
            raise Exception(f"Вызов метода {self.simulate.__name__} возможен только в режиме симуляции")

        self.__check_init()
        self.__calculate_indicators()
        # В режиме симуляции прогоняем готовый датафрейм за весь период пошагово через логику советника
        for bar_datetime, bar_quote in self.quotes.iterrows():
            self.__decide_macd_ema(bar_datetime)
            self.__algo_1(bar_datetime)

    def handle_kline(self, bar_datetime: pd.Timestamp, open: float, high: float, low: float, close: float, completed: bool):
        if self.simulate_mode is True:
            raise Exception(f"Выполнение метода {self.handle_kline.__name__} в режиме симуляции запрещено!")

        self.__check_init()
        if completed is True:
            # Свеча завершилась. Записываем ее в датафрейм
            self.quotes.loc[bar_datetime] = [open, high, low, close]
            # Удаляем старую котировку, размер датасета остается неименным
            self.quotes = self.quotes.drop(self.quotes.index[0])
        else:
            # В текущем баре пришла новая котировка. Выполняем контрольный цикл обработки
            # Пока здесь ничего не делаем, задел на будущее
            return

        # Пересчитываем индикаторы с учетом поступившего нового бара
        self.__calculate_indicators()
        # Выполняем обработку
        self.__decide_macd_ema(bar_datetime)

    def __decide_macd_ema(self, bar_datetime: pd.Timestamp):
        # print(f"Index: {bar_datetime}")
        # print(f"quotes: \n {self.quotes.loc[bar_datetime]}\n")
        # print(f"macd: \n {self.df_macd.loc[bar_datetime]}\n")
        # print(f"ema: \n {self.df_ema.loc[bar_datetime]}\n")
        row = self.quotes.loc[bar_datetime]
        tc = pd.Timestamp(bar_datetime)
        bar_dt = tc.tz_localize('UTC').astimezone('Europe/Moscow')
        macd_trend = self.__get_macd_trend(bar_datetime)
        ema_trend = self.__get_ema_trend(bar_datetime)

        # print(f"=== macd_trend = {macd_trend} ema_trend = {ema_trend}")
        do_open_long = False
        do_close_long = False
        do_open_short = False
        do_close_short = False

        if ema_trend == TrendDirection.UNDEF or macd_trend == TrendDirection.UNDEF:
            # print(f"----- {bar_datetime}: Тренд еще не определен. Решение не принимается.\n")
            return
        # Счетчик увеличится только если он был запущен, а запускается он при закрытии позиции
        self.counter_after_close_position.increment()

        # print(f"{bar_dt}: {row['Open']} - {row['High']} - {row['Low']} - {row['Close']}")

        if self.have_long is True:
            #  ---------------------------------------------------------------------
            #  Если уже есть открытая позиция Long - ищем точку выхода
            #  На MACD внимание не обращаем - ищем выход только по EMA
            #  ---------------------------------------------------------------------
            # TODO: здесь можно корректировать правила выхода из лонга: по флету или по смене тренда
            if ema_trend == TrendDirection.DOWN and macd_trend == TrendDirection.DOWN:
                self.signal_long -= 1
                if self.signal_long <= -1 * self.BARS_TO_DECIDE_OUT:
                    # Закрываем позицию на покупку
                    do_close_long = True
                    self.signal_long = 0
            else:
                #  Не начитали нужно количество свечей, обнуляемся
                self.signal_long = 0

           # if self.UseIchimokuGDC && self.IsDeadCross():
           #    # Закрываем позицию на покупку
           #    DoCloseLong = true;
           #    Print("=== ВЫХОД ИЗ ПОЗИЦИИ ПО UseIchimokuGDC ===");

            #  Если стоит ограничение по времени удержания открытых позиций - проверяем его
            if do_close_long is False and self.LONG_HOLD_DEADLINE != time(0, 0):
                if self.__check_deadline(self.LONG_HOLD_DEADLINE, bar_datetime.time()) == CheckDeadline.AFTER_DEADLINE:
                    do_close_long = True
                    logger.info(f"Сигнал на принудительное закрытие длинной позиции "
                                f"по времени: {self.LONG_HOLD_DEADLINE}")
        elif self.have_short is False:
            #  ---------------------------------------------------------------------
            #  Позиции Long нет, и Short тоже нет - только тогда ищем точку входа Long
            #  Если Short есть - ничего не делаем, ждем пока Short тоже закроется
            #  ---------------------------------------------------------------------
            if macd_trend == TrendDirection.UP:
                if ema_trend == TrendDirection.UP:
                    self.signal_long += 1
                    if self.signal_long >= self.BARS_TO_DECIDE_IN:
                        do_open_long = True
                        self.signal_long = 0
                        # logger.info("=== READY TO OPEN LONG ===")
                        #  Проверяем наличие ограничений по входу от Ichimoku
                        if self.USE_ICHIMOKU_SS and self.__is_price_inside_cloud(bar_datetime):
                            do_open_long = False
                            print("=== BUY CANCELLED BY ICHIMOKU : price inside cloud ===")
                        # if ( DoOpenLong & & UseIchimokuTSKS & & (IsFlatTSKS() == true) )
                        #     DoOpenLong = false;
                        #     Print("=== BUY CANCELLED BY ICHIMOKU : flat by TS & KS ===");
                        #  Если стоит ограничение по времени открытия длинной позиции - проверяем его
                        if do_open_long is True and self.LONG_OPEN_DEADLINE != time(0, 0):
                            if self.__check_deadline(self.LONG_OPEN_DEADLINE, bar_datetime.time()) == CheckDeadline.BEFORE_DEADLINE:
                                do_open_long = False
                                logger.info(f"BUY CANCELLED BY TIME DEADLINE: "
                                            f" {self.LONG_OPEN_DEADLINE}")
                else:
                    #  Не начитали нужно количество свечей, обнуляемся
                    self.signal_long = 0

        if self.have_short:
            #  ---------------------------------------------------------------------
            #  Если уже есть открытая позиция Short - ищем точку выхода
            #  На MACD внимание не обращаем - ищем выход только по EMA
            #  ---------------------------------------------------------------------
            # TODO: здесь можно корректировать правила выхода из шорта: по флету или по смене тренда
            if ema_trend == TrendDirection.UP:
                self.signal_short += 1
                if self.signal_short >= self.BARS_TO_DECIDE_OUT:
                    # Закрываем позицию на продажу
                    do_close_short = True
                    self.signal_short = 0
            else:
                # Не начитали нужно количество свечей, обнуляемся
                self.signal_short = 0

            # if (UseIchimokuGDC & & (IsGoldenCross() == true))
            #     #  Закрываем позицию на продажу
            #     DoCloseShort = true;
            #     Print("=== ВЫХОД ИЗ ПОЗИЦИИ ПО UseIchimokuGDC ===");

            #  Если стоит ограничение по времени удержания открытых позиций - проверяем его
            if do_close_short is False and self.SHORT_HOLD_DEADLINE != time(0, 0):
                if self.__check_deadline(self.SHORT_HOLD_DEADLINE, bar_datetime.time()) == CheckDeadline.AFTER_DEADLINE:
                    do_close_short = True
                    logger.info(f"Сигнал на принудительное закрытие кортокой позиции по времени: {self.SHORT_HOLD_DEADLINE}")
        elif self.have_long is False:
            #  ---------------------------------------------------------------------
            #  Позиции Short нет, и Long тоже нет - только тогда ищем точку входа Short
            #  Если Long есть - ничего не делаем, ждем пока Long тоже закроется
            #  ---------------------------------------------------------------------
            if macd_trend == TrendDirection.DOWN:
                if ema_trend == TrendDirection.DOWN:
                    self.signal_short -= 1
                    if self.signal_short <= -1 * self.BARS_TO_DECIDE_IN:
                        # Открываем позицию на продажу
                        do_open_short = True
                        self.signal_short = 0
                        # logger.info("=== READY TO OPEN SHORT ===")

                        # #  Проверяем наличие ограничений по входу от Ichimoku
                        # if (UseIchimokuSS & & (IsPriceInsideCloud(latest_price) == true) )
                            # DoOpenShort = false;
                            # Print("=== SELL CANCELLED BY ICHIMOKU : price inside cloud ===");
                        #
                        # if ( DoOpenShort & & UseIchimokuTSKS & & (IsFlatTSKS() == true) )
                            # DoOpenShort = false;
                            # Print("=== SELL CANCELLED BY ICHIMOKU : flat by TS & KS ===");

                        #  Если стоит ограничение по времени открытия короткой позиции
                        if do_open_short is True and (
                                self.SHORT_OPEN_STARTLINE != time(0, 0) or
                                self.SHORT_OPEN_DEADLINE != time(0, 0)):
                            if self.__check_deadline(self.SHORT_OPEN_DEADLINE, bar_datetime.time()) == CheckDeadline.AFTER_DEADLINE:
                                do_open_short = False
                                logger.info(f"SELL CANCELLED BY TIME DEADLINE (разрешенный интервал закончился): {self.SHORT_OPEN_DEADLINE}")
                            if self.__check_deadline(self.SHORT_OPEN_STARTLINE, bar_datetime.time()) == CheckDeadline.BEFORE_DEADLINE:
                                do_open_short = False
                                logger.info(f"SELL CANCELLED BY TIME STARTLINE (разрешенный интервал не наступил): {self.SHORT_OPEN_STARTLINE}")
            else:
                #  Не начитали нужно количество свечей, обнуляемся
                self.signal_short = 0

        if do_close_long or do_close_short:
            self.__close_position(bar_datetime)
            # Включаем счетчик баров после закрытия позиции
            self.counter_after_close_position.start()
        else:
            #  Нет необходимости закрывать позиции
            if self.USE_TRAILING_STOP:
                # self.__process_trailing_stop()
                pass

        if (self.TRADE_LONG and do_open_long) or (self.TRADE_SHORT and do_open_short):
            if self.BARS_WAIT_AFTER_DEAL > 0:
                if self.counter_after_close_position.started and \
                   self.counter_after_close_position.counter < self.BARS_WAIT_AFTER_DEAL:
                    #  Еще не завершена пауза по ожиданию нужного количества баров после закрытия прошлой позиции
                    logger.debug(f"Еще не завершена пауза по ожиданию нужного количества баров "
                                 f"({self.counter_after_close_position.counter}/{self.BARS_WAIT_AFTER_DEAL}) "
                                 f"после закрытия прошлой позиции")
                    return
                else:
                    # Нужное количество баров отсчитали, останавливаем счетчик
                    logger.debug(f"Нужное количество баров после закрытия позиции пропустили, останавливаем счетчик")
                    self.counter_after_close_position.stop()

        if self.TRADE_LONG and do_open_long:
            self.__open_position(PositionType.LONG, bar_datetime)

        if self.TRADE_SHORT and do_open_short:
            self.__open_position(PositionType.SHORT, bar_datetime)

        # print(f"----- signal_ling = {self.signal_long} signal_short = {self.signal_short}")

    def __close_position(self, bar_datetime: pd.Timestamp):
        if self.position is None:
            raise Exception("Нет открытой позиции")

        # Последующие поля должны заполняться после открытия позиции на бирже!!!
        if self.simulate_mode is True:
            self.position.close_time = datetime.now(timezone.utc)
            row = self.quotes.loc[bar_datetime]
            self.position.close_rate = Decimal(row['Close'])
            self.position.close_fee_coin = self.coin_pair.coin_base
            self.position.close_fee_value = self.position.volume * Decimal(self.FEE_RATE_PRC/100)
            self.position.close_trades = ""
        else:
            self.post_request_close_position()

        self.position.calc_pnl()
        self.have_long = False
        self.have_short = False

        self.pnl_total += self.position.pnl
        self.deals_total += 1
        if self.position.pnl > 0:
            self.deals_profit += 1
        else:
            self.deals_loss += 1
        self.volume_total += self.position.volume

        self.__debug_print(bar_datetime, f"ЗАКРЫТА ПОЗИЦИЯ {self.position.position_type.upper()} "
                                         f"OPEN={round(self.position.open_rate,2)} "
                                         f"CLOSE={round(self.position.close_rate,2)} "
                                         f"PNL={round(self.position.pnl,2)}")
        # logger.info(f"!!!!! {bar_datetime} === ЗАКРЫТА ПОЗИЦИЯ {self.position.position_type.upper()}!!!!!")

    def __open_position(self, position_type: str,  bar_datetime: pd.Timestamp):
        self.position = Position()
        self.position.exchange = self.exchange
        self.position.coin_pair = self.coin_pair
        # Определяем объем позиции в соответствии с настройками эксперта
        self.position.position_type = position_type

        # Последующие поля должны заполняться после открытия позиции на бирже!!!
        if self.simulate_mode is True:
            self.position.open_time = datetime.now(timezone.utc)
            # Текущую котировку получаем из массива котировок, и на ее основе рассчитывается объем сделки
            row = self.quotes.loc[bar_datetime]
            self.position.open_rate = Decimal(row['Close'])
            self.position.volume = self.__calc_volume()
            self.position.open_fee_coin = self.coin_pair.coin_base
            self.position.open_fee_value = self.position.volume * Decimal(self.FEE_RATE_PRC/100)
            self.position.open_trades = ""
            self.position.source = "simulation"
        else:
            # Сначала получаем текущую котировку для расчета объема сделки, а потом уже выходим на биржу
            self.position.open_rate = redis_server.get_quote(self.symbol)
            self.position.volume = self.__calc_volume()
            self.post_request_open_position()

        self.have_long = True if position_type == PositionType.LONG else False
        self.have_short = True if position_type == PositionType.SHORT else False

        self.__debug_print(bar_datetime, f"ОТКРЫТА ПОЗИЦИЯ {self.position.position_type.upper()} "
                                         f"OPEN={round(self.position.open_rate,2)}")
        # logger.info(f"!!!!!  {bar_datetime} === ОТКРЫТА ПОЗИЦИЯ {position_type.upper()} !!!!!")

    def post_request_open_position(self):
        raise Exception("post_request_open_position is not implemented!")

    def post_request_close_position(self):
        raise Exception("post_request_close_position is not implemented!")

    def __calc_volume(self) -> Decimal:
        if self.TRADE_VALUE_QUOTE_COIN > 0:
            return Decimal(round(self.TRADE_VALUE_QUOTE_COIN / self.position.open_rate, settings.DIGITS_IN_COINS))
        else:
            raise Exception("Виды расчета объема сдеплки кроме TRADE_VALUE_QUOTE_COIN еще не реализованы")

    def __calculate_indicators(self):
        col = DataframeColumns.CLOSE if self.MA_APPLIED_PRICE == PriceType.CLOSE else DataframeColumns.OPEN
        self.df_ema = pta.ma(MAModes.SMA, self.quotes[col], length=self.MA_PERIOD)
        self.df_macd = pta.macd(self.quotes_macd[DataframeColumns.CLOSE],
                                self.MACD_FAST_EMA_PERIOD,
                                self.MACD_SLOW_EMA_PERIOD,
                                self.MACD_SMA_PERIOD)
        self.df_ichomoku = pta.ichimoku(self.quotes['High'],
                                        self.quotes['Low'],
                                        self.quotes['Close'])[0]

    def __get_macd_trend(self, bar_datetime: pd.Timestamp) -> int:
        """Определяет текущий тренд: 1 - восходящий, -1 - нисходящий, 0 - флэт или не удалось определить"""
        # TODO: сделать корректную проверку Timeframe-ов
        row = self.df_macd.loc[:bar_datetime].tail(1).iloc[0]
        close = self.quotes.loc[bar_datetime]['Close']
        # if self.MACD_TIMEFRAME > self.timeframe:
        #     row = self.df_macd.loc[:bar_datetime].tail(1).iloc[0]
        # else:
        #     row = self.df_macd.loc[bar_datetime]

        value_main: float = row[self.macd_col_name]
        value_signal: float = row[self.macd_signalma_col_name]
        value_histogram = row[self.macd_histogram_col_name]

        if value_main != value_main or value_signal != value_signal:
            return TrendDirection.UNDEF

        value_main = round(value_main, settings.DIGITS_IN_COINS)
        value_signal = round(value_signal, settings.DIGITS_IN_COINS)

        # if abs(value_main - value_signal) < self.MACD_EQUAL_DEVIATION_VAL:
        #     trend = TrendDirection.FLAT
        if abs(value_histogram/close*100.0) < self.MACD_EQUAL_DEVIATION_PRC:
            trend = TrendDirection.FLAT
        else:
            if value_main > value_signal:
                trend = TrendDirection.UP
            elif value_main < value_signal:
                trend = TrendDirection.DOWN
            else:
                trend = TrendDirection.FLAT

        # self.__debug_print(bar_datetime, f"MACD main={value_main} signal={value_signal} "
        #                                  f"trend={TrendDirection.get_trend_text(trend)}")

        return trend

    def __get_ema_trend(self, bar_datetime: pd.Timestamp):
        ema_value = self.df_ema.loc[bar_datetime]
        if ema_value is None or ema_value != ema_value:
            return TrendDirection.UNDEF

        ema_value = round(ema_value, settings.DIGITS_IN_COINS)


        if self.ema_prev_value is None:
            self.ema_prev_value = ema_value
            return TrendDirection.UNDEF

        if self.ema_prev_value_2 is None:
            self.ema_prev_value_2 = self.ema_prev_value
            self.ema_prev_value = ema_value
            return TrendDirection.UNDEF
        
        if abs(self.ema_prev_value_2 - ema_value)/self.ema_prev_value_2 * 100 < self.MA_EQUAL_DEVIATION_PRC:
            # Если значения практически равны - считаем что у нас флет
            trend = TrendDirection.FLAT
        elif self.ema_prev_value_2 - ema_value > 0:
            # Если предыдущее значение больше текущего - тренд вниз
            trend = TrendDirection.DOWN
        elif ema_value - self.ema_prev_value_2 > 0:
            # Если текущее значение больше предыдущего - тренд вверх
            trend = TrendDirection.UP
        else:
            trend = self.ema_prev_trend

        # self.__debug_print(bar_datetime, f"EMA prev_value={self.ema_prev_value} current_value={ema_value} "
        #                                  f"trend={TrendDirection.get_trend_text(trend)}")

        self.ema_prev_trend = trend
        self.ema_prev_value_2 = self.ema_prev_value
        self.ema_prev_value = ema_value

        return trend

    def __is_price_inside_cloud(self, bar_datetime: pd.Timestamp):
        ichi_values = self.df_ichomoku.loc[bar_datetime]
        ssa_val = ichi_values[0]
        ssb_val = ichi_values[1]
        close_val = self.quotes.loc[bar_datetime]['Close']
        if close_val >= ssa_val and close_val <= ssb_val:
            return True
        else:
            return False

    def __check_deadline(self, deadline: time, current: time):
        if (current.hour >= deadline.hour) or \
           (current.hour == deadline.hour and current.min >= deadline.min):
            return CheckDeadline.AFTER_DEADLINE
        else:
            return CheckDeadline.BEFORE_DEADLINE


    def __check_trend_simple(self, bars: pd.DataFrame, bar_datetime: pd.Timestamp,
                             bars_back: int = 2, deviation_prc: float = 0.5) -> int:
        ix_current = bars.index.get_loc(bar_datetime)
        ix_prev = ix_current - bars_back
        if ix_prev < 0:
            return TrendDirection.UNDEF

        close_current = bars.iloc[ix_current]['Close']
        close_prev = bars.iloc[ix_prev]['Close']
        delta = close_current - close_prev
        deviation = close_current * deviation_prc / 100.0
        if abs(delta) <= deviation:
            return TrendDirection.FLAT

        return TrendDirection.DOWN if delta < 0 else TrendDirection.UP

    @property
    def result(self) -> str:
        rep = f"Объем каждой сделки: {self.TRADE_VALUE_QUOTE_COIN}$\n" \
              f"Общее количество сделок: {self.deals_total}\n" \
              f"  -- доходных: {self.deals_profit} ({round(self.deals_profit/self.deals_total * 100, 2)})%\n" \
              f"  -- убыточных: {self.deals_loss} ({round(self.deals_loss/self.deals_total * 100, 2)})%\n" \
              f"Суммарный доход: {round(self.pnl_total, 2)}$ {round(self.pnl_total/Decimal(100.00)*100, 2)}%\n" \
              f"Суммарный объем (в монетах): {round(self.volume_total, 2)}\n" \
              f"Суммарный объем комиссии (в монетах): {round(self.volume_total * Decimal(self.FEE_RATE_PRC/100), 2)}\n" \
              f"Суммарный объем комиссии (в $ по курсу последней сделки): " \
              f"{round(self.volume_total * self.position.open_rate * Decimal(self.FEE_RATE_PRC / 100), 2)}"
        return rep

    def __debug_print(self, bar_datetime, msg):
        tc = pd.Timestamp(bar_datetime)
        bar_dt = tc.tz_localize('UTC').astimezone('Europe/Moscow')
        print(f"{bar_dt} --- {msg}")