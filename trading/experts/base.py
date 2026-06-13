import pandas as pd
from django.conf import settings
from datetime import datetime
from decimal import Decimal
# from datetime import datetime
# from core.common.classes import OrderDir, OrderType, OrderParams


class TradeSignal:
    BUY = "Buy"
    SELL = "Sell"
    NOTHING = "Nothing"


class PriceType:
    OPEN = 'Open'
    CLOSE = 'Close'


class MAModes:
    EMA = 'ema'
    SMA = 'sma'


class Timeframe:
    m1 = "1"
    m3 = "3"
    m5 = "5"
    m15 = "15"
    m30 = "30"
    h1 = "60"
    h2 = "120"
    h4 = "240"
    h6 = "360"
    h12 = "720"
    day = 'D'
    month = 'M'
    week = 'W'

    minutes = {m1: 1, m3: 3, m5: 5, m15: 15, m30: 30,
               h1: 60, h2: 120, h4: 240, h6: 360, h12: 720,
               day: 1440, week: 10080, month: 43200}


class DataframeColumns:
    DATETIME = 'DateTime'
    OPEN = 'Open'
    HIGH = 'High'
    LOW = 'Low'
    CLOSE = 'Close'
    VOLUME = 'Volume'
    cols = {DATETIME, OPEN, HIGH, LOW, CLOSE, VOLUME}


class TrendDirection:
    UP = "Up"
    DOWN = "Down"
    FLAT = "Flat"
    UNDEF = "Undef"

    @classmethod
    def get_trend_text(cls, trend: str) -> str:
        if trend == TrendDirection.UP:
            return "UP"
        elif trend == TrendDirection.DOWN:
            return "DOWN"
        elif trend == TrendDirection.FLAT:
            return "FLAT"
        else:
            return "UNDEF"


class CheckDeadline:
    AFTER_DEADLINE = 2
    BEFORE_DEADLINE = 1
    CHECK_DEADLINE_ERROR = 0


class BarsCounter:
    def __init__(self):
        self.counter: int = 0
        self.started: bool = False

    def start(self):
        if self.started is False:
            self.started = True
            self.counter = 0
        else:
            raise Exception("Попытка запуска уже запущенного ранее счетчика!")

    def stop(self):
        self.started = False

    def reset(self):
        self.counter = 0

    def increment(self):
        if self.started is True:
            self.counter += 1

    def decrement(self):
        if self.started is True:
            self.counter -= 1


class CandleType:
    BULL = "Bull"
    BEAR = "Bear"
    DOJI = "Doji"


class Bar:
    """Объект представляет один бар на графике"""

    def __init__(self):
        self.datetime = datetime.min
        self.open = Decimal('0')
        self.high = Decimal('0')
        self.low = Decimal('0')
        self.close = Decimal('0')
        self.volume = Decimal('0')

    def set_values(self, dt, op, hi, lo, cl, vl):
        self.datetime = dt
        self.open = op
        self.high = hi
        self.low = lo
        self.close = cl
        self.volume = vl

    def load(self, row):
        """Загрузка значения бара из строки датафрейма"""
        self.datetime = row[DataframeColumns.DATETIME]
        self.open = round(Decimal(row[DataframeColumns.OPEN].item()), settings.DIGITS_IN_COINS)
        self.high = round(Decimal(row[DataframeColumns.HIGH].item()), settings.DIGITS_IN_COINS)
        self.low = round(Decimal(row[DataframeColumns.LOW].item()), settings.DIGITS_IN_COINS)
        self.close = round(Decimal(row[DataframeColumns.CLOSE].item()), settings.DIGITS_IN_COINS)
        self.volume = round(Decimal(row[DataframeColumns.VOLUME].item()), settings.DIGITS_IN_COINS)

    def get_candle_type(self, equal_deviation_prc: Decimal = Decimal("0.02")) -> str:
        """
        Определяет и возвращает тип свечи
        :param equal_deviation_prc: допустимое отклонение от равенства в % (при определении свечи Doji)
        :return:
        """
        delta = self.close - self.open
        if abs(delta)/self.close*Decimal(100) < equal_deviation_prc:
            return CandleType.DOJI
        elif delta > 0:
            return CandleType.BULL
        else:
            return CandleType.BEAR

    @property
    def pandas_row(self):
        new_row = {DataframeColumns.DATETIME: self.datetime,
                   DataframeColumns.OPEN: self.open,
                   DataframeColumns.HIGH: self.high,
                   DataframeColumns.LOW: self.low,
                   DataframeColumns.CLOSE: self.close,
                   DataframeColumns.VOLUME: self.volume}
        return new_row

    @property
    def pandas_df(self):
        return pd.DataFrame([self.pandas_row])


# class Order:
#     def __init__(self, order_dir: str, order_size: Decimal = Decimal('0'), order_rate: Decimal = Decimal('0')):
#         if order_dir not in OrderDir.CHOICES:
#             raise ValueError(f"order_dir должен быть один из {OrderDir.CHOICES}")
#         self.__order_dir = order_dir
#         self.__order_size = order_size
#         self.__order_rate = order_rate
#
#     def __eq__(self, other):
#         result = self.__order_dir == other.order_dir \
#                  and self.__order_rate == other.order_rate \
#                  and self.__order_size == other.order_size
#         return result
#
#
#     @property
#     def order_dir(self):
#         return self.__order_dir
#
#     @property
#     def order_size(self):
#         return self.__order_size
#
#     @property
#     def order_rate(self):
#         return self.__order_rate

# class Bar:
#     def __init__(self):
#         time = datetime.min
#         open = float(0)
#         high = float(0)
#         low = float(0)
#         close = float(0)
