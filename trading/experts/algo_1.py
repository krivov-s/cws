from django.conf import settings
from trading.experts.base_expert import BaseExpert
from trading.experts.base import MAModes, PriceType, Timeframe, DataframeColumns, CheckDeadline, TrendDirection
from trading.experts.base import BarsCounter, CandleType, TradeSignal
from core.models import UserExchange, CoinPair, Trade
import pandas as pd
import pandas_ta as pta
from decimal import Decimal
from core.redis import redis_global as redis_server

import logging
logger = logging.getLogger(__name__)


class ExpAlgo1(BaseExpert):
    def __init__(self,
                 symbol: str,
                 exchange: UserExchange,
                 timeframe: str = 'D',
                 telegram_chat_id: str = "",
                 send_info_every_bar: bool = False):
        super().__init__(symbol, exchange, timeframe, telegram_chat_id, send_info_every_bar)

        self.EXIT_CANDLES_COUNT = 4
        """Количество подряд свечей, противоположных тренду, для закрытия позиции"""

        self.TRADE_VALUE_QUOTE_COIN: Decimal = Decimal(100)
        """ Фиксированная сумма в котируемой монете, используемая для открытия позиции"""

        self.STOP_LOSS_PCT: Decimal = Decimal(0.2)
        """Уровень stop_loss (% от цены открытия позиции)"""

        self.TAKE_PROFIT_1_PCT: Decimal = Decimal(0.5)
        """Уровень 1-го take_profut-а (% от цены открытия позиции)"""

        self.TAKE_PROFIT_1_VOLUME_PCT: Decimal = Decimal(90)
        """% от позиции, который должен закрыться по 1-му ТП"""

        self.TAKE_PROFIT_1_BREAK_EVEN: bool = False
        """Перевод сделки в безубыток после 1-го take_profut-а"""

        self.MACD_EQUAL_DEVIATION_PRC: Decimal = Decimal(0.03)
        """Порог отклонения значений разницы MACD - SIGNAL (гистограммы) в проценте от цены актива, 
        если текущее отношение гистограммы к цене актива меньше - считаем что имеем продолжение предыдущего тренда. 
        Чем выше волатильность актива - тем больше это значение. Для BTC - примерно 0.02, ETH - 0.03
        Чем выше значение - тем больше сглаживание (пропуск колебаний около нуля)"""

        self.MACD_FAST_EMA_PERIOD: int = 12
        """Период быстрой средней MACD"""

        self.MACD_SLOW_EMA_PERIOD: int = 26
        """Период медленной средней MACD"""

        self.MACD_SMA_PERIOD: int = 9
        """Период сигнальной линии MACD"""

        self.MACD_TIMEFRAME: str = self._timeframe
        """Таймфрейм, на котором строится MACD"""

        self.USE_ICHIMOKU_SS: bool = False
        """SSA&SSB Ichimoku для поиска флетов"""

        self.USE_ICHIMOKU_TS_KS: bool = False
        """Tenkan&Kijun Ichimoku для поиска флетов"""

        self.USE_ICHIMOKU_GDC: bool = False
        """Golden&DeadCross Ichimoku для доп точек выхода"""

        # region === Вспомогательные переменные ===
        # Формируем имена колонок у индикатора. Взято из кода индикатора.
        # Если потом что-то изменится - нужно будет править.
        _props = f"_{self.MACD_FAST_EMA_PERIOD}_{self.MACD_SLOW_EMA_PERIOD}_{self.MACD_SMA_PERIOD}"
        self.macd_col_name = f"MACD{_props}"
        self.macd_histogram_col_name = f"MACDh{_props}"
        self.macd_signalma_col_name = f"MACDs{_props}"

        # self.macd_trend = TrendDirection.UNDEF
        # self.macd_trend_prev = TrendDirection.UNDEF
        self.df_macd_trend = pd.DataFrame(columns=['Trend', 'Signal', 'SignalTrend'])

        self.tp1: bool = False
        # endregion

    # region ========== Переопределенные виртуальные методы ==========
    def _required_history_bars(self) -> int:
        return max(self.MACD_FAST_EMA_PERIOD,
                   self.MACD_SLOW_EMA_PERIOD,
                   self.MACD_SMA_PERIOD) * 2

    def _calculate_indicators(self) -> bool:        # , bar_datetime: pd.Timestamp
        if len(self._quotes) < self._required_history_bars():
            # self._debug_print(bar_datetime, "Недостаточно данных для расчета индикаторов")
            return False

        self.df_macd = pta.macd(self._quotes[DataframeColumns.CLOSE],
                                self.MACD_FAST_EMA_PERIOD,
                                self.MACD_SLOW_EMA_PERIOD,
                                self.MACD_SMA_PERIOD)
        self.df_ichomoku = pta.ichimoku(self._quotes[DataframeColumns.HIGH],
                                        self._quotes[DataframeColumns.LOW],
                                        self._quotes[DataframeColumns.CLOSE])[0]

        return True

    def _check_close_long(self) -> (Decimal, Decimal):
        close = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])
        high = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.HIGH])
        low = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.LOW])
        if self.tp1 is False:
            # Уровень 1-го (промежуточного) TP или SL
            tp1_price = self._position.open_rate * (1 + self.TAKE_PROFIT_1_PCT / 100)
            if low <= tp1_price <= high:
                self.tp1 = True
                volume = self._position.volume * self.TAKE_PROFIT_1_VOLUME_PCT / 100
                return volume, tp1_price

        if self.STOP_LOSS_PCT > 0:
            sl1_price = self._position.open_rate * (1 - self.STOP_LOSS_PCT / 100)
            if low <= sl1_price <= high:
                volume = self._position.volume
                return volume, sl1_price

        # Проверяем, вдруг у нас сработал безубыток
        if self.__simulate_mode is True:
            volume, rate = self._check_break_even(bar_datetime)
            if volume > 0:
                self.tp1 = False
                return volume, rate

        # Выход ищем по 3 медвежьи свечи подряд
        if self._check_same_candles(bar_datetime, self.EXIT_CANDLES_COUNT, CandleType.BEAR) is True:
            self.tp1 = False
            return self._position.volume, close

        # Дополнительно проеряем MACD
        if self._get_macd_signal(bar_datetime) == TradeSignal.SELL:
            self.tp1 = False
            return self._position.volume, close

        return Decimal(0), Decimal(0)

    def _check_close_short(self, bar_datetime: pd.Timestamp) -> (Decimal, Decimal):
        close = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])
        high = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.HIGH])
        low = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.LOW])
        if self.tp1 is False:
            tp1_price = self._position.open_rate * (1 - self.TAKE_PROFIT_1_PCT / 100)
            if close <= tp1_price:
                self.tp1 = True
                volume = self._position.volume * self.TAKE_PROFIT_1_VOLUME_PCT / 100
                return Decimal(volume), Decimal(tp1_price)

        if self.STOP_LOSS_PCT > 0:
            sl1_price = self._position.open_rate * (1 + self.STOP_LOSS_PCT / 100)
            if low <= sl1_price <= high:
                volume = self._position.volume
                return volume, sl1_price

        # Проверяем, вдруг у нас сработал безубыток
        if self.__simulate_mode is True:
            volume, price = self._check_break_even(bar_datetime)
            if volume > 0:
                self.tp1 = False
                return volume, price

        # Выход ищем по 3 бычьи свечи подряд
        if self._check_same_candles(bar_datetime, self.EXIT_CANDLES_COUNT, CandleType.BULL) is True:
            self.tp1 = False
            return self._position.volume, close

        # Дополнительно проеряем MACD
        if self._get_macd_signal(bar_datetime) == TradeSignal.BUY:
            self.tp1 = False
            return self._position.volume, close
        else:
            return Decimal(0), Decimal(0)

    def _check_open_long(self, bar_datetime: pd.Timestamp) -> (Decimal, Decimal):
        # Если цена внутри облака Ichimoku - не открываем позицию
        if self._is_price_inside_cloud(bar_datetime) is True:
            return Decimal(0), Decimal(0)

        if self._get_macd_signal(bar_datetime) == TradeSignal.BUY:
            close = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])
            return self._get_volume_to_trade(bar_datetime), close

        return Decimal(0), Decimal(0)

    def _check_open_short(self, bar_datetime: pd.Timestamp) -> (Decimal, Decimal):
        # Если цена внутри облака Ichimoku - не открываем позицию
        if self._is_price_inside_cloud(bar_datetime) is True:
            return Decimal(0), Decimal(0)

        if self._get_macd_signal(bar_datetime) == TradeSignal.SELL:
            close = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])
            return self._get_volume_to_trade(bar_datetime), close

        return Decimal(0), Decimal(0)

    def _on_process_intermediate_kline(self, bar_datetime: pd.Timestamp, op: Decimal, hi: Decimal,
                                       lo: Decimal, cl: Decimal, vol: Decimal):
        """Метод обработки промежуточных изменений котировки. На этапе отладки отслеживаем и фиксируем промежуточные TP"""
        pass

    def _on_before_analyze_bar(self):
        """Метод вызывается в самом начале обработки бара (на старте метода _analyze_bar)"""
        # При вызове _get_macd_signal происходит первичный расчет тренда и сигналов и сохраняется в df_macd_trend.
        # При последующих выховах с данным bar_datetime рассчитанные значения возьмутся из датафрейма df_macd_trend.
        self._get_macd_signal()

        close = Decimal(round(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE], 2))
        macd_trend_row = self.df_macd_trend.loc[bar_datetime]
        macd_row = self.df_macd.loc[bar_datetime]
        signal = macd_trend_row['Signal']
        trend = macd_trend_row['Trend']
        signal_trend = macd_trend_row['SignalTrend']
        hist = macd_row[self.macd_histogram_col_name]
        msg = f"Close = {close: 10.4f} macd_hist = {hist: 7.4f} macd_trend_row: [{signal:7} {trend:5} {signal_trend:5}]\n"
        self.__log_decision_process(msg)

    def _on_after_analyze_bar(self, bar_datetime: pd.Timestamp):
        """Метод вызывается после завершения обработки бара"""
        super()._on_after_analyze_bar(bar_datetime)
    # endregion

    def _check_break_even(self, bar_datetime: pd.Timestamp) -> (Decimal, Decimal):
        """Проверка срабатывания уровня безубытка (в режиме симуляции). Возвращает кортеж (Объем, Цена)"""
        volume = Decimal(0)
        if self.TAKE_PROFIT_1_BREAK_EVEN is True:
            row = self._quotes.loc[bar_datetime]
            sl_level = self._position.open_rate
            if Decimal(row['Low']) <= sl_level <= Decimal(row[DataframeColumns.HIGH]):
                volume = self._position.volume
                return volume, sl_level
        return volume, 0

    def _get_macd_signal(self) -> str:
        """
        Возвращает TradeSignal полученный на основании MACD (смена тренда на противоположный)
        :param bar_datetime: анализируемый бар
        :return: TradeSignal
        """
        try:
            # Если сигнал уже был рассчитан - он просто возвращается
            macd = self.df_macd_trend.iloc[-1]
            return macd['Signal']
        except KeyError:
            df_macd_filtered = self.df_macd_trend.loc[:bar_datetime]
            if len(df_macd_filtered) == 0:
                # macd_trend_prev = TrendDirection.UNDEF
                macd_signal_trend_prev = TrendDirection.UNDEF
            else:
                macd_prev = df_macd_filtered.iloc[-1]
                # macd_trend_prev = macd_prev['Trend']
                macd_signal_trend_prev = macd_prev['SignalTrend']

            macd_trend = self._get_macd_trend(bar_datetime)
            if macd_trend in (TrendDirection.FLAT, TrendDirection.UNDEF):
                self.df_macd_trend.loc[bar_datetime] = [macd_trend, TradeSignal.NOTHING, macd_signal_trend_prev]
                return TradeSignal.NOTHING

            if macd_trend == TrendDirection.UP and macd_signal_trend_prev in (TrendDirection.DOWN, TrendDirection.UNDEF):
                signal = TradeSignal.BUY
                macd_signal_trend = macd_trend
            elif macd_trend == TrendDirection.DOWN and macd_signal_trend_prev in (TrendDirection.UP, TrendDirection.UNDEF):
                signal = TradeSignal.SELL
                macd_signal_trend = macd_trend
            else:
                signal = TradeSignal.NOTHING
                macd_signal_trend = macd_signal_trend_prev

            self.df_macd_trend.loc[bar_datetime] = [macd_trend, signal, macd_signal_trend]
            # self._debug_print(bar_datetime, f"macd: === {macd_trend}, {signal}, {macd_signal_trend}")
            # print(self.df_macd_trend)
            return signal

    def _get_macd_trend(self, bar_datetime: pd.Timestamp) -> str:
        """Определяет текущий тренд по MACD"""
        row = self.df_macd.loc[bar_datetime]
        close = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])

        value_main: Decimal = Decimal(row[self.macd_col_name])
        value_signal: Decimal = Decimal(row[self.macd_signalma_col_name])
        value_histogram: Decimal = Decimal(row[self.macd_histogram_col_name])

        # Проверяем, что MACD нормально рассчитался, если нет - определить тренд невозможно
        if value_main != value_main or value_signal != value_signal:
            return TrendDirection.UNDEF

        # value_main = round(value_main, settings.DIGITS_IN_COINS)
        # value_signal = round(value_signal, settings.DIGITS_IN_COINS)

        diff = Decimal(abs(value_histogram/close*100))
        if diff < self.MACD_EQUAL_DEVIATION_PRC:
            return TrendDirection.FLAT
        else:
            if value_main > value_signal:
                return TrendDirection.UP
            elif value_main < value_signal:
                return TrendDirection.DOWN
            else:
                return TrendDirection.FLAT

    def _is_price_inside_cloud(self, bar_datetime: pd.Timestamp):
        ichi_values = self.df_ichomoku.loc[bar_datetime]
        ssa_val = ichi_values[0]
        ssb_val = ichi_values[1]

        if ssa_val != ssa_val or ssb_val != ssb_val:
            # Если индикатор не рассчитан - выходим
            return False

        close_val = self._quotes.loc[bar_datetime][DataframeColumns.CLOSE]
        if ssa_val <= close_val <= ssb_val:
            return True
        else:
            return False

    def _get_volume_to_trade(self, bar_datetime: pd.Timestamp):
        if self.wallet_balance <= 0:
            raise Exception("Отсутствует свободный баланс для торговли")

        rate = Decimal(self._quotes.loc[bar_datetime][DataframeColumns.CLOSE])
        volume = Decimal(self.wallet_balance / rate)
        return volume
