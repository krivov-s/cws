# import time
from django.conf import settings
import pandas as pd
# from pandas.core.series import Series
from datetime import datetime, time, timezone
from decimal import *
from trading.experts.base import DataframeColumns, CheckDeadline, TrendDirection
from trading.experts.base import CandleType, Bar  # BarsCounter,
from trading.experts.exchange_order import ExchangeOrder
from trading.models import Position, PositionType
from core.models import UserExchange, CoinPair, Trade
from core.common.classes import OrderDir, OrderType
import core.ws.ws_bybit as ws_bybit
from core.common import bybit
from core.redis import redis_global as redis_server

import logging

logger = logging.getLogger(__name__)


class BaseExpert:
    """Базовый класс для создания экспертов."""
    def __init__(self,
                 symbol: str,
                 exchange: UserExchange,
                 timeframe: str = 'D',
                 telegram_chat_id: str = "",
                 send_info_every_bar: bool = False,
                 log_decision_process: bool = False):
        """
        Первичная инициализация эксперта

        :param symbol: Символ (торговая пара), на которой будет работать эксперт, в формате BTC/USDT
        :param exchange: Биржа, на которой будут совершаться сделки и откуда будем брать котировки для индикаторов
        :param timeframe: Основной таймфрейм, на котором будет работать эксперт
        :param telegram_chat_id: При установке chat_id в этот чат будут отправляться сообщения о действиях советника
        :param send_info_every_bar: Присылать в телеграм краткую информацию о результатах обработки каждого бара
        :param log_decision_process: протоколировать процесс принятиия решения на каждом баре, если установлен еще и send_info_every_bar - то эта информация будет направляться еще и в телеграм
        """

        self.__check_init_params(exchange, symbol, timeframe)
        # region ========== Базовые параметры. ==========
        self.__symbol = symbol.upper()
        self.__coin_pair = CoinPair.get_coin_pair(self.__symbol)
        self.__exchange = exchange
        self.__timeframe = timeframe
        self.__simulate_mode = False
        self.__telegram_chat_id = telegram_chat_id
        self.__send_info_every_bar = send_info_every_bar
        self.__log_decision_process = log_decision_process
        self.__log_decision_process_message: str = ""
        self.__base_order_sum = Decimal('0')
        """Переменная-буфер для записи логики принятии решения на каждом баре для последующего вывода в лог"""
        # endregion

        # ==================== рабочий датафрейм с котировками ====================
        self._quotes = None
        # =========================================================================

        # region ========== Настраиваемые параметры эксперта ==========
        self.__depo: Decimal = Decimal('0')
        """Начальный баланс, который дается эксперту в управление"""

        self.TRADE_LONG: bool = True
        """Торговать LONG (покупки): эксперту разрешено работать с лонгами"""

        self.TRADE_SHORT: bool = True
        """Торговать SHORT (продажи): эксперту разрешено работать с шортами"""

        self.FEE_RATE_PRC: Decimal = Decimal('0.06')
        """"Ставка комиссии в % (используется в режиме симуляции)"""

        self.TRADE_VALUE_PCT: Decimal = Decimal('10')
        """Процент от выделенного депозита, используемый для открытия позиций"""

        self.ORDER_SIZE_INCR_PRC: Decimal = Decimal('20')
        """Процент увеличения размера базового ордера с каждым последующим усреднением"""

        # self.TRADE_VALUE_BASE_COIN: Decimal = Decimal(0.1)
        """ Фиксированная сумма в базовой монете, используемая для открытия позиции"""

        # self.TRADE_VALUE_QUOTE_COIN: Decimal = Decimal(100)
        """ Фиксированная сумма в котируемой монете, используемая для открытия позиции"""

        # self.STOP_LOSS_PCT: float = 1.0
        # """Уровень stop_loss (% от цены открытия позиции)"""
        #
        # self.TAKE_PROFIT_1_PCT: float = 0.5
        # """Уровень 1-го take_profut-а (% от цены открытия позиции)"""
        #
        self.USE_TRAILING_STOP = False
        """Использовать Trailing Stop"""
        # endregion

        # region ========== Ордера, стоящие в очереди на исполнение на бирже ==========
        # В данных переменных временно сохраняются ордера, отправленные на биржу, до их исполнения или отмены
        # Управление данными переменными осуществляется в _generate_tarde и _check_trades_on_exchange
        self.__order_open: ExchangeOrder | None = None
        """Ордер на открытие или увеличение существующей позиции"""
        self.__order_tp: ExchangeOrder | None = None
        """Ордер take_profit"""
        self.__order_sl: ExchangeOrder | None = None
        """Ордер stop_loss"""
        # endregion

        # region ========== Вспомогательные переменные ===========
        # self._initialized = False
        # """Флаг того, что первичная инициализация была успешно пройдена"""
        # self._signal_long = 0
        # """Количество непрерывных баров, на которых сработали условия Long"""
        # self._signal_short = 0
        # """Количество непрерывных баров, на которых сработали условия Short"""
        self._pnl_total: Decimal = Decimal(0)
        self._deals_total: int = 0
        self._deals_profit: int = 0
        self._deals_loss: int = 0
        self._deals_long = 0
        self._deals_long_profit = 0
        self._deals_long_loss = 0
        self._deals_short = 0
        self._deals_short_profit = 0
        self._deals_short_loss = 0
        self._volume_total = Decimal(0)
        # self.counter_after_close_position = BarsCounter()
        self._position: Position | None = None
        """Позиция, открытая экспертом."""
        self._current_bar: Bar = Bar()
        """Последний завершенный бар (бар с которым осуществляется работа в текущий момент)"""

        self.reset_expert()

        self._bybit = ws_bybit.WsBybit(self.name)
        self._bybit.endpoint = "wss://stream.bybit.com/v5/public/linear"
        self._bybit.timeframe = self.__timeframe

        self._redis_channel = self.__symbol.replace("/", "").upper()
        self._bybit_symbol = self.__symbol.replace("/", "").upper()
        self._quotes = pd.DataFrame(columns=[DataframeColumns.DATETIME, DataframeColumns.OPEN, DataframeColumns.HIGH,
                                             DataframeColumns.LOW, DataframeColumns.CLOSE, DataframeColumns.VOLUME])
        # self.quotes.set_index('DateTime')
        # endregion

    def reset_expert(self):
        self._pnl_total: Decimal = Decimal(0)
        self._deals_total: int = 0
        self._deals_profit: int = 0
        self._deals_loss: int = 0
        self._deals_long = 0
        self._deals_long_profit = 0
        self._deals_long_loss = 0
        self._deals_short = 0
        self._deals_short_profit = 0
        self._deals_short_loss = 0
        self._volume_total = Decimal(0)
        # self.counter_after_close_position = BarsCounter()
        # TODO: продумать в какой момент сохранять позицию в БД
        self.init_position()
        self._current_bar = Bar()

    def init_position(self):
        self._position: Position = Position()
        self._position.exchange = self.__exchange
        self._position.coin_pair = self.__coin_pair
        if self.__simulate_mode is True:
            # Установка числа ордеров в 0 включает режим ручного изменения
            self._position.orders_count = 0

    @staticmethod
    def __check_init_params(exchange, symbol, timeframe):
        if len(symbol) <= 0:
            raise Exception("Не передан символ")
        if exchange is None or type(exchange) != UserExchange:
            raise Exception("Не передана биржа")
        if exchange.name != settings.EXCHANGE_BYBIT:
            raise Exception("Работа советника поддерживается только с биржей bybit")
        if len(timeframe) <= 0:
            raise Exception("Не передан timeframe")

    def check_params(self):
        if self.TRADE_SHORT is True and self.TRADE_LONG is True:
            raise ValueError("Торговля эксперта одновременно и Long и Short пока еще не реализована, только Long или Short")

        if self.USE_TRAILING_STOP is True:
            raise ValueError("Торговля эксперта в режиме TrailingStop пока еще не реализована")

        if self.depo == Decimal(0):
            raise ValueError("Работа эксперта с нулевым балансом невозможна")

        # Вызов виртуального метода для проверки параметров дочернего класса (основного эксперта)
        self._check_expert_params()

    # region ========== Свойства эксперта ==========

    @property
    def name(self):
        return f"{self.__class__.__name__}_{self.__symbol}"

    def __repr__(self):
        return self.name

    def __str__(self):
        return self.name

    @property
    def symbol(self):
        return self.__symbol

    @property
    def coin_pair(self):
        return self.__coin_pair

    @property
    def exchange(self):
        return self.__exchange

    @property
    def timeframe(self):
        """Таймфрейм, на котором работает советник"""
        return self.__timeframe

    @property
    def telegram_chat_id(self):
        return self.__telegram_chat_id

    @property
    def current_bar(self) -> Bar:
        """Текущий бар (наиболее поздний завершенный бар) таймфрейма :py:attr:`~.BaseExpert.timeframe`. Заполняется в методе :py:meth:`df_get_last_index`. Тип - :py:class:`Bar`"""
        return self._current_bar

    @property
    def depo(self):
        return self.__depo

    @depo.setter
    def depo(self, dep: Decimal):
        self.__depo = dep

    @property
    def base_order_sum(self):
        """Сумма базового единичного ордера на открытие позиции или усреднение. При усреднении размер ордера
        каждый раз увеличивается на :py:attr:`ORDER_SIZE_INCR_PRC` процентов."""
        if self.__base_order_sum == Decimal('0'):
            self.__base_order_sum = self.depo * self.TRADE_VALUE_PCT / Decimal('100')
        else:
            self.__base_order_sum * (1 + self.ORDER_SIZE_INCR_PRC / Decimal('100') * self._position.orders_open_count)
            return self.__base_order_sum

    @property
    def simulate_mode(self):
        """True, если эксперт находится в режиме симуляции (был вызван метод :py:meth:`simulate`)"""
        return self.__simulate_mode

    @property
    def have_long(self):
        """Если True - есть текущая открытая длинная позиция"""
        if self._position.is_empty() is False and self._position.position_type == PositionType.LONG:
            return True
        else:
            return False

    @property
    def have_short(self):
        """Если True - есть текущая открытая короткая позиция"""
        if self._position.is_empty() is False and self._position.position_type == PositionType.SHORT:
            return True
        else:
            return False

    # @property
    # def last_quote_index(self):
    #     """Возвращает последний индекс из датафрейма с котировками"""
    #     return self.quotes.index[-1]
    #
    # @property
    # def last_quote_row(self):
    #     """Возвращает последнюю котировку из датафрейма"""
    #     return self.quotes.loc[self.last_quote_index]
    #
    # @staticmethod
    # def df_get_last_index(df: pd.DataFrame):
    #     """Сервисный метод: возвращает значение последнего индекса переданного датафрейма"""
    #     return df.index[-1]
    #
    # @staticmethod
    # def df_get_last_row(df: pd.DataFrame):
    #     """Сервисный метод: возвращает последнюю строку переданного датафрейма"""
    #     return df.iloc[-1]

    # endregion

    # region ========== Виртуальные переопределяемые методы ==========
    def _check_expert_params(self):
        """Виртуальный метод для проверки корректности настроечных параметров дочернего класса"""
        raise NotImplementedError("Данный метод необходимо переопределять - должен проверить корректность всех "
                                  "настроечных параметров советника (дочернего класса). Если что не так - "
                                  "выкинуть ValueError exception")

    def _required_history_bars(self) -> int:
        raise Exception("Данный метод необходимо переопределять: должен вернуть минимально требуемое кол-во баров для работы")

    def _calculate_indicators(self) -> bool:
        """Данный виртуальный метод переопределяется с целью расчета нужных для советника индиктаоров.
        Вызывается после поступления каждого следующего бара."""
        raise NotImplementedError("Данный метод необходимо переопределять: вернуть True в случае успешного расчета "
                                  "индиктаров. Если вернуть False - работа советника на текущем баре будет остановлена.")

    def _check_close_long(self) -> ExchangeOrder:
        """
        Проверить, нужно ли закрывать открытую long-позицию. Если необходимо закрыть позицию - объем д.б. > 0

        :return: Объект - описание с требуемым ордером
        :rtype: ExchangeOrder
        """
        raise NotImplementedError("Данный метод необходимо переопределять: "
                                  "если нужно закрыть длинную позицию - должен вернуть объем трейда на закрытие и цену."
                                  "Если ничего не нужно делать - должен вернуть 0,0")

    def _check_close_short(self) -> ExchangeOrder:
        """
        Проверить, нужно ли закрывать открытую short-позицию. Если необходимо закрыть позицию - объем д.б. > 0

        :return: Объект - описание с требуемым ордером
        :rtype: ExchangeOrder
        """
        raise NotImplementedError("Данный метод необходимо переопределять: "
                                  "если нужно закрыть короткую позицию - должен вернуть объем трейда на закрытие и цену."
                                  "Если ничего не нужно делать - должен вернуть 0")

    def _check_open_long(self) -> ExchangeOrder:
        """
        Проверить, нужно ли открывать long-позицию. Если необходимо - объем д.б. > 0

        :return: Объект - описание с требуемым ордером
        :rtype: ExchangeOrder
        """
        raise NotImplementedError("Данный метод необходимо переопределять: "
                                  "если нужно открыть длинную позицию - должен вернуть объем трейда на открытие и цену."
                                  "Если ничего не нужно делать - должен вернуть 0")

    def _check_open_short(self) -> ExchangeOrder:
        """
        Проверить, нужно ли открывать short-позицию. Если необходимо - объем д.б. > 0

        :return: Объект - описание с требуемым ордером
        :rtype: ExchangeOrder
        """
        raise NotImplementedError("Данный метод необходимо переопределять: "
                                  "если нужно открыть короткую позицию - должен вернуть объем трейда на открытие и цену."
                                  "Если ничего не нужно делать - должен вернуть 0")

    def _on_process_intermediate_kline(self, op: Decimal, hi: Decimal, lo: Decimal, cl: Decimal, vol: Decimal):
        """Виртуальны метод обработки промежуточных изменений котировки. Переопределяется в дочерних классах
        в случае наличия необходимости обработки промежуточных состояний бара (например - отловить ПАМП и сформировать
        ордер на фиксацию позиции). Метод НЕ ВЫЗЫВАЕТСЯ в момент прихода завершающего тика."""
        if self.simulate_mode is True:
            if len(self._position.orders_open) > 0:
                orders_to_del = []
                for order in self._position.orders_open:
                    if lo <= order.rate <= hi:
                        # Ордер попал в диапазон - исполняем его
                        self._accept_trade(order)
                        orders_to_del.append(order)

                for order in orders_to_del:
                    self._position.orders_open.remove(order)

    def _on_before_analyze_bar(self):
        """
        Метод вызывается в самом начале обработки бара (на старте метода :py:meth:`_analyze_bar`).
        :py:attr:`current_bar` уже сформирован.
        """
        pass

    def _on_after_analyze_bar(self):
        """Метод вызывается после завершения обработки бара (при завершении метода :py:meth:`_analyze_bar`)"""
        # if self.telegram_chat_id != "" and self.log_decision_process_message != "":
        #     redis_server.push_msg_to_telegram_queue(self.log_decision_process_message,
        #                                             chat_id=self.telegram_chat_id)
        if self.__log_decision_process_message != "":
            if self.__log_decision_process_message[-1] == "\n":
                self.__log_decision_process_message = self.__log_decision_process_message[:-1]
            logger.info(self.__log_decision_process_message)

    # def after_open_position(self, bar_datetime: pd.Timestamp, volume: Decimal) -> None:
    #     """Метод вызывается после успешного открытия позиции"""
    #     pass
    #
    # def after_close_position(self, bar_datetime: pd.Timestamp, volume: Decimal) -> None:
    #     """Метод вызывается после успешного закрытия позиции"""
    #     pass
    # endregion

    # region ========== Основные публичные методы ==========
    def simulate(self, test_quotes: pd.DataFrame):
        self.__simulate_mode = True
        self.check_params()

        # В режиме симуляции прогоняем готовый датафрейм за весь период пошагово через логику советника

        if not {DataframeColumns.DATETIME, DataframeColumns.OPEN, DataframeColumns.HIGH,
                DataframeColumns.LOW, DataframeColumns.CLOSE, DataframeColumns.VOLUME}.issubset(test_quotes.columns):
            err_str = f"Переданный датафрейм с котировками не содержит нужные колонки: " \
                      f"{DataframeColumns.cols}"
            raise Exception(err_str)

        # По аналогии с "боевым" режимом заносим в массив котировок минимально необходимый объем
        # остальное "скармливаем" последовательно.
        required_history_bars = self._required_history_bars()
        self._quotes = test_quotes.head(required_history_bars + 1)
        rest_quotes = test_quotes.iloc[required_history_bars + 1:]

        # if self._calculate_indicators(None) is False:
        #     self._debug_print(pd.Timestamp.now(), "Не удалось рассчитать индикаторы. Симуляция невозможна.")
        #     return
        # При нарезке DataFrame индексы сохраняются, поэтому bar_index начнется не с 0 а с (required_history_bars + 1)
        for bar_index, bar_quote in rest_quotes.iterrows():
            # self._debug_print(bar_datetime, "Новый бар...")
            self._handle_kline(bar_quote[DataframeColumns.DATETIME], bar_quote[DataframeColumns.OPEN],
                               bar_quote[DataframeColumns.HIGH], bar_quote[DataframeColumns.LOW],
                               bar_quote[DataframeColumns.CLOSE], bar_quote[DataframeColumns.VOLUME], True)

            # self._analyze_bar(bar_index)
            # self.handle_kline(bar_datetime, bar_quote['Open'], bar_quote['High'],
            #                   bar_quote['Low'], bar_quote['Close'],
            #                   bar_quote['Volume'], True)

    def start(self):
        self.__simulate_mode = False
        self.check_params()
        required_history_bars = self._required_history_bars()
        self._quotes = bybit.get_quotes_history(self._bybit_symbol, self.__timeframe, required_history_bars + 1)
        self.__start_bybit_stream()

    def stop(self):
        self.__stop_bybit_stream()
    # endregion

    # region ========== Основные рабочие методы (protected) ==========
    def _handle_kline(self, bar_datetime: pd.Timestamp, op: Decimal, hi: Decimal, lo: Decimal, cl: Decimal,
                      vol: Decimal, completed: bool):
        if completed is True:
            # Свеча завершилась. Записываем ее в датафрейм
            self._current_bar.set_values(bar_datetime, op, hi, lo, cl, vol)
            self._quotes = pd.concat([self._quotes, self.current_bar.pandas_df], ignore_index=True)
            # self.quotes = self.quotes.append(candle.pandas_row, ignore_index=True)

            # next_index = self.quotes.index[-1] + 1
            # self.quotes.loc[next_index] = [bar_datetime, open, high, low, close, volume]
            # self.quotes.loc[bar_datetime] = [open, high, low, close, volume]

            # Удаляем лишние котировки (те что больше минимально необходимого размера истории с данными)
            # При удалении первой строки фрейма индекс также удаляется, если было от 1 до 50, станет от 2 до 50.
            # При расчете индикаторов на базе фрейма с котировками, индексы сохраняются: во фрейме с индикаторами
            # индекс также будет от 2 до 50, поэтому значением индекса можно оперировать при поиске значения индикатора
            if len(self._quotes) > self._required_history_bars():
                self._quotes = self._quotes.drop(self._quotes.index[0])
            # print(self.quotes)
        else:
            # В текущем баре пришла новая котировка. Выполняем контрольный цикл обработки
            # Пока здесь ничего не делаем, задел на будущее
            self._on_process_intermediate_kline(op, hi, lo, cl, vol)
            return

        # Проверяем биржу, может быть исполнились какие-то лимитные ордера
        self.__check_trades_on_exchange()

        # Пересчитываем индикаторы с учетом поступившего нового бара
        if self._calculate_indicators() is True:
            # Выполняем обработку только если индикаторы корректно пересчитались,
            # если вдруг не хватает баров - расчет сделан не будет
            self._analyze_bar()

    def _analyze_bar(self):
        """
        Метод, анализирующий последний поступивший бар. Бар уже записан в :py:attr:`current_bar`
        """
        self.__log_decision_process_message = ""
        self._debug_print(f"Бар {self.current_bar.datetime: %Y-%m-%d %H:%M} ")

        # -------------------------------------------------------------------------------------
        # Вызов виртуального метода перед началом обработки
        # -------------------------------------------------------------------------------------
        self._on_before_analyze_bar()

        # -------------------------------------------------------------------------------------
        # ПО УМОЛЧАНИЮ - НИЧЕГО ОТКРЫВАТЬ/ЗАКРЫВАТЬ НЕ НУЖНО, ВСЕ ОБЪЕКТЫ НУЛЕВЫЕ
        # -------------------------------------------------------------------------------------
        open_long = ExchangeOrder()
        close_long = ExchangeOrder()
        open_short = ExchangeOrder()
        close_short = ExchangeOrder()

        # -------------------------------------------------------------------------------------
        # ПРОВЕРКА НАЛИЧИЯ УСЛОВИЙ НА ЗАКРЫТИЕ И ОТКРЫТИЕ ПОЗИЦИЙ
        # -------------------------------------------------------------------------------------
        if self.TRADE_LONG is True:
            if self.have_long is True:
                # Если уже есть открытая позиция Long - ищем точку выхода из Long,
                close_long = self._check_close_long()
            if close_long is False:
                # Если закрывать Long не нужно - ищем точку входа или увеличения позиции Long
                open_long = self._check_open_long()

        if self.TRADE_SHORT is True:
            if self.have_short is True:
                # Если уже есть открытая позиция Short - ищем точку выхода из Short
                close_short = self._check_close_short()
            if close_short is False:
                # Если закрывать Short не нужно - ищем точку входа или увеличения позиции Short
                open_short = self._check_open_short()

        # -------------------------------------------------------------------------------------
        # СНАЧАЛА ЗАКРЫВАЕМ ПОЗИЦИИ, ЕСЛИ ЕСТЬ ТАКОЕ УСЛОВИЕ
        # -------------------------------------------------------------------------------------
        if close_long is True:
            self._generate_trade(close_long)
            # self._position.orders.append(close_long)
            # self.__close_position(close_long)
            # Включаем счетчик баров после закрытия позиции
            # self.counter_after_close_position.start()
        if close_short is True:
            self._generate_trade(close_short)
            # self._position.orders.append(close_short)
            # self.__close_position(close_short)
            # Включаем счетчик баров после закрытия позиции
            # self.counter_after_close_position.start()

        # -------------------------------------------------------------------------------------
        # ТЕПЕРЬ ОТКРЫВАЕМ ПОЗИЦИИ, ЕСЛИ ЕСТЬ ТАКОЕ УСЛОВИЕ
        # -------------------------------------------------------------------------------------
        if open_long is True:
            self._generate_trade(open_long)
            # self.__open_position(open_long)
        if open_short is True:
            self._generate_trade(open_short)
            # self.__open_position(open_short)

        # -------------------------------------------------------------------------------------
        # Вызов виртуального метода после обработки бара
        # -------------------------------------------------------------------------------------
        self._on_after_analyze_bar()

        # -------------------------------------------------------------------------------------
        # Отправка сообщений (при необходимости)
        # -------------------------------------------------------------------------------------
        if self.__send_info_every_bar is True and self.__telegram_chat_id != "":
            redis_server.push_msg_to_telegram_queue(self.__log_decision_process_message, self.__telegram_chat_id)

    def _generate_trade(self, order: ExchangeOrder):
        """В зависимости от режима работа метод или отправит ордер на биржу или нет."""
        if order.is_empty():
            return

        # if order in self.order
        if order.rate == Decimal('0'):
            # Ордер должен исполняться по рыночной цене
            if self.simulate_mode is True:
                # В режиме симуляции сразу же запихиваем ордер в позицию, типа он тут же исполнился.
                order.rate = self.current_bar.close
                self._accept_trade(order)
            else:
                self._send_order_to_exchange(order)
        else:
            # Лимитный ордер. Будет исполнен позже
            if self.simulate_mode is True:
                self._position.orders_open.append(order)
            else:
                self._send_order_to_exchange(order)

    def __close_position(self, order: ExchangeOrder) -> bool:
        if self._position is None or self._position.is_empty():
            raise InvalidOperation("Попытка закрыть несуществующую позицию")

        if order.rate == Decimal(0):
            raise ValueError("Передано требование закрыть позицию ордером с нулевой суммой!")

        if self._position.position_type == PositionType.LONG and order.direction == OrderDir.BUY:
            raise ValueError("Передано требование закрыть позицию LONG ордером BUY!")

        if self._position.position_type == PositionType.SHORT and order.direction == OrderDir.SELL:
            raise ValueError("Передано требование закрыть позицию SHORT ордером SELL!")

        # Последующие поля должны заполняться после открытия позиции на бирже!!!
        trade = Trade()
        trade.trade_type = OrderType.CLOSE
        trade.volume = order.volume
        trade.trade_dir = order.direction
        if self.__simulate_mode is True:
            if order.rate == Decimal('0'):
                raise ValueError("В режиме симуляции ордер, переданный для исполнения, должен содержать цену")
            # В режиме симуляции нужно проверить, а цена закрытия цеплялась текущим баром?
            # Вообще это уже проверялось ранее, но хрен с ним, подстрахуемся.
            if self.current_bar.low <= order.rate <= self.current_bar.high:
                trade.rate = order.rate
                trade.fee_coin = self.__coin_pair.coin_quote
                trade.fee_value = trade.volume * Decimal(self.FEE_RATE_PRC / 100) * order.rate
                trade.source = "simulation"
                trade.trade_time = datetime.now(timezone.utc)
                trade.trade_id = "simulate_id"
                self._position.add_exchange_order(trade)
            else:
                raise InvalidOperation("Режим симуляции: текущий бар не позволяет закрыть позицию по требуемой цене")
        else:
            self._send_order_to_exchange(trade)
            # self._position.add_trade(trade)

        self._volume_total += order.volume

        if self._position.volume != 0:
            sname = "Частичное закрытие позиции"
        else:
            sname = "Полное закрытие позиции"
            self._pnl_total += self._position.pnl
            self._deals_total += 1
            if self._position.pnl > 0:
                self._deals_profit += 1
            else:
                self._deals_loss += 1
            if self._position.position_type == PositionType.LONG:
                self._deals_long += 1
                if self._position.pnl > 0:
                    self._deals_long_profit += 1
                else:
                    self._deals_long_loss += 1
            else:
                self._deals_short += 1
                if self._position.pnl > 0:
                    self._deals_short_profit += 1
                else:
                    self._deals_short_loss += 1

        # TODO: В боевом режиме нужно корректно рассчитать комиссии, с учетом монеты, в которой она берется.
        #  Сейчас по сути это посчитано неправильно.
        if self._position.position_type == PositionType.LONG:
            # Продаем монеты (закрываем Long)
            self.depo += (trade.volume * trade.rate + trade.fee_value)
        else:
            # Откупаем проданные ранее "несуществующие" монеты (закрываем Short)
            self.depo -= (trade.volume * trade.rate - trade.fee_value)

        msg1 = f"{'PROFIT' if self._position.pnl > 0 else 'LOSS'} " \
               f"{sname} {self._position.position_type.upper()} " \
               f"VOLUME={order.volume: 10.5f} " \
               f"OPEN={self._position.open_rate: 10.5f} " \
               f"CLOSE={trade.rate: 10.5f} " \
               f"PNL={self._position.pnl: 10.5f} "

        if self._position.volume == 0:
            # При полном закрытии позиции печатаем еще и кошелек
            msg1 += f"Wallet={self.depo: 10.5f}"
            self.reset_expert()

        self._add_log_message(msg1)
        # logger.info(msg1)

        if self.__telegram_chat_id != "":
            msg = f"{self.name} " \
                  f"<b>{'PROFIT' if self._position.pnl > 0 else 'LOSS'}</b>\n" \
                  f"{sname} {self._position.position_type.upper()}\n" \
                  f"VOLUME={round(order.volume, 5)}\n" \
                  f"OPEN={round(self._position.open_rate, 2)}\n" \
                  f"CLOSE={round(trade.rate, 2)}\n" \
                  f"PNL={round(self._position.pnl, 2)}\n" \
                  f"Wallet={round(self.depo, 2)}"
            redis_server.push_msg_to_telegram_queue(msg, chat_id=self.__telegram_chat_id)

        return True

        # self._debug_print(bar_datetime, msg)

    def __open_position(self, order: ExchangeOrder):
        """В этот метод прилетает сделка, которая уже была исполнена на бирже (или из режима симуляции)"""
        if order.volume == 0:
            raise ValueError("Объем сделки не должен быть равен нулю")

        if order.rate == Decimal(0):
            raise ValueError("Передано требование открыть позицию ордером с нулевой суммой!")

        if self._position.position_type == PositionType.LONG and order.direction == OrderDir.SELL:
            raise ValueError("Передано требование открыть позицию LONG ордером SELL!")

        if self._position.position_type == PositionType.SHORT and order.direction == OrderDir.BUY:
            raise ValueError("Передано требование открыть позицию SHORT ордером BUY!")

        # Для новой позиции устанавливаем ее тип по направлению ордера, открывающего ее => будет сделано внутри позиции
        # if self._position.is_empty():
        #     self._position.position_type = PositionType.LONG if order.direction == OrderDir.BUY else PositionType.SHORT

        # Последующие поля должны заполняться после открытия позиции на бирже!!!
        trade = Trade()
        trade.trade_type = OrderType.OPEN
        trade.volume = order.volume
        trade.trade_dir = order.direction
        if self.__simulate_mode is True:
            if order.rate == Decimal('0'):
                raise ValueError("В режиме симуляции ордер, переданный для исполнения, должен содержать цену")
            # row = self.quotes.loc[bar_datetime]
            trade.rate = order.rate
            trade.fee_coin = self.__coin_pair.coin_quote
            trade.fee_value = order.volume * Decimal(self.FEE_RATE_PRC / 100) * order.rate
            trade.source = "simulation"
            trade.trade_time = datetime.now(timezone.utc)
            trade.trade_id = "simulate_id"
            self._position.add_exchange_order(trade)
        else:
            # TODO: здесь нельзя делать вызов к бирже, он уже произошел ранее в _analyze_bar() -> _generate_trade()
            self._send_order_to_exchange(trade)
            # self._position.add_trade(trade)

        # TODO: В боевом режиме нужно корректно рассчитать комиссии, с учетом монеты, в которой она берется.
        #  Сейчас по сути это посчитано неправильно.
        if self._position.position_type == PositionType.LONG:
            # Покупаем монеты
            self.depo -= (trade.volume * trade.rate + trade.fee_value)
        else:
            # Продаем монеты
            self.depo += (trade.volume * trade.rate - trade.fee_value)

        msg1 = f"Открыта позиция {self._position.position_type.upper()} " \
               f"VOLUME={order.volume: 10.5f} OPEN={trade.rate: 10.5f}"
        self._add_log_message(msg1)
        # logger.info(msg1)

        msg = f"{self.name}\nОткрыта позиция {self._position.position_type.upper()}\n" \
              f"VOLUME={round(order.volume, 5)}\nOPEN={round(trade.rate, 2)}\n"
        if self.__telegram_chat_id != "":
            redis_server.push_msg_to_telegram_queue(msg, chat_id=self.__telegram_chat_id)

        # self._debug_print(bar_datetime, msg1)
        # logger.info(f"!!!!!  {bar_datetime} === ОТКРЫТА ПОЗИЦИЯ {position_type.upper()} !!!!!")

    def _send_order_to_exchange(self, order: ExchangeOrder) -> bool:
        """Отправка на биржу ордера на исполнение"""
        # TODO: После отправки ордера на биржу нужно добавить его в ._position.orders
        #  чтобы потом отследить результат исполнения на бирже и пересчитать все параметры.
        #  в идеале - выдать ордер, подписаться на исполнение, и как только исполнится - сразу же скорректировать
        #  ордера TP/SL ( при необходимости)
        raise NotImplementedError("_send_trade_to_exchange is not implemented!")

    def __on_trade_received(self):
        """Метод вызывается после получения с биржи информации об исполненных ордерах. Это может быть из метода
        __check_trades_on_exchange или по подписке с биржи.
        Отсюда должен быть вызван self.__accept_trade(trade) чтобы обработать ордер и пересчитать позицию"""
        # self._accept_trade(trade)
        raise NotImplementedError("_check_trades_on_exchange is not implemented!")

    def __check_trades_on_exchange(self):
        """Опрос биржи и получение информации об исполненных ордерах. 
        Далее должен быть вызван self.__on_trade_received(trade) чтобы обработать ордер, пересчитать позицию 
        и скорректировать текущие ордера"""
        # TODO: можно конечно опрашивать биржу на каждом баре, но лучше бы подписаться на события, и сделать так
        #  чтобы по приходу каждого события о совершении сделки сюда прилетало сообщение, после чего сразу же
        #  скорректировать ордера TP/SL ( при необходимости)
        # self._accept_trade(trade)
        raise NotImplementedError("_check_trades_on_exchange is not implemented!")

    def __start_bybit_stream(self):
        self._bybit.connect()
        self._bybit.subscribe_with_callback(self._bybit_symbol, self.__timeframe, self.__on_quote_received)
        logger.info(f"Успешная подписка на котировки с {settings.EXCHANGE_BYBIT}, "
                    f"торговая пара {self._bybit_symbol}, "
                    f"таймфрейм: {self.__timeframe}")

    def __stop_bybit_stream(self):
        logger.info("Останавливаем поток данных с биржи")
        if self._bybit is not None and self._bybit.is_connected():
            self._bybit.ws.close()
            # if self.bybit.is_connected():
            #     logger.error("Bybit is still connected...")
            #     time.sleep(1)
            # if self.bybit.is_connected():
            #     logger.error("Bybit is still connected...")
            #     time.sleep(1)
            # if self.bybit.is_connected():
            #     logger.error("Bybit is still connected... Exiting")
            # self.bybit.exit()
        self._bybit = None

    def __on_quote_received(self, msg):
        quote_data = msg['data'][0]
        op = Decimal(quote_data['open'])
        hi = Decimal(quote_data['high'])
        lo = Decimal(quote_data['low'])
        cl = Decimal(quote_data['close'])
        vol = Decimal(quote_data['volume'])
        completed = bool(quote_data['confirm'])
        timestamp_ms = quote_data['timestamp']
        dt = datetime.utcfromtimestamp(int(timestamp_ms) / 1000)
        self._handle_kline(pd.Timestamp(dt), op, hi, lo, cl, vol, completed)
    # endregion

    # region ========== Вспомогательные сервисные методы и свойства ==========
    def _get_bar(self, bar_num: int) -> Bar:
        """ Возвращает бар (объект Bar) с требуемым номером (0 - текущий)

        :param bar_num: номер бара, 0 - текущий, 1 - предыдущий и т.д.
        :return: бар
        :rtype: Bar
        """
        if bar_num == 0:
            return self.current_bar

        if bar_num < 0:
            raise ValueError("Аргумент bar_num должен быть больше или равен нулю")

        ix_last: int = self._quotes.index[-1]
        ix_prev: int = ix_last - bar_num
        bar = Bar()
        bar.load(self._quotes.iloc[ix_prev])
        return bar

    @staticmethod
    def __check_deadline(deadline: time, current: time):
        if (current.hour >= deadline.hour) or \
                (current.hour == deadline.hour and current.min >= deadline.min):
            return CheckDeadline.AFTER_DEADLINE
        else:
            return CheckDeadline.BEFORE_DEADLINE

    def _check_trend_simple(self, bars_back: int = 2, deviation_prc: float = 0.5) -> str:
        ix_last = self._quotes.index[-1]
        ix_prev = ix_last - bars_back
        if ix_prev < 0:
            return TrendDirection.UNDEF

        bar_prev = Bar()
        bar_prev.load(self._quotes.iloc[ix_prev])

        close_current = self.current_bar.close
        close_prev = bar_prev.close
        delta = close_current - close_prev
        deviation = close_current * deviation_prc / 100.0
        if abs(delta) <= deviation:
            return TrendDirection.FLAT

        return TrendDirection.DOWN if delta < 0 else TrendDirection.UP

    def _accept_trade(self, order: ExchangeOrder) -> None:
        """Метод вызывается после того, как на бирже был исполнен ордер (или в режиме симуляции после того как он
        *типа* был исполнен на бирже).
        Задача - осуществить коррректный перерасчет позиции и, возможно, **перенос TP/SL** с учетом новых данных
        TODO: доделать перенос TP/SL с учетом перерасчета по совершенному трейду!!!

        :param order: информация об ордере, который был исполнен на бирже
        :type order: ExchangeOrder
        """
        if order.is_empty():
            return

        if self._position.position_type == "":
            self.__open_position(order)
        elif self._position.position_type == PositionType.LONG:
            if order.direction == OrderDir.BUY:
                self.__open_position(order)
            else:
                self.__close_position(order)
        elif self._position.position_type == PositionType.SHORT:
            if order.direction == OrderDir.SELL:
                self.__open_position(order)
            else:
                self.__close_position(order)
        else:
            raise ValueError(f"Неизвестный тип позиции: {self._position.position_type} в объекте Position")

    def _debug_print(self, msg):
        if settings.DEBUG is True:
            tc = self.current_bar.datetime
            # bar_dt = tc.tz_localize('UTC').astimezone('Europe/Moscow')
            print(f"{tc} --- {msg}")
            # print(f"{bar_dt} --- {msg}")
            logger.info(f"Bar: {self.current_bar.datetime} --- {msg}")

    def _add_log_message(self, message):
        if self.__log_decision_process is True:
            self.__log_decision_process_message += message

    def _check_same_candles(self, candle_count: int, candle_type: int) -> bool:
        """
        Проверка, что candle_count последовательных свечей одного и того же типа candle_type
        Если candle_count == 0 - проверка не осуществляется
        :param candle_count:
        :param candle_type:
        :return:
        """
        if candle_count == 0:
            return False
        ix = self._quotes.index[-1]  # берем последний индекс
        ix_0 = ix - candle_count
        if ix_0 < 0:
            return False
        for i in range(ix, ix_0, -1):
            c = Bar()
            c.load(self._quotes.iloc[i])
            ctype = c.get_candle_type()
            if ctype != candle_type and ctype != CandleType.DOJI:
                return False

        return True

    # endregion
