import time
import datetime
from django.conf import settings
from django.test import TestCase  # , SimpleTestCase
import pandas as pd
import pandas_ta as pta
from common_lib import security
from core.common import bybit
from core.models import UserPortfolio, UserExchange, CoinPair
# from trading.experts import ema_macd
# from trading.experts.algo_1 import ExpAlgo1
# from trading.experts.base import Timeframe

settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['trade_expert']
from logging import config
config.dictConfig(settings.LOGGING)


class TestStrategy(TestCase):

    def __init__(self, method_name):
        super().__init__(method_name)
        self.user = None
        self.exchange = None

    @classmethod
    def setUpTestData(cls):
        ret, TestStrategy.user = security.check_create_user('test', 'test', 111111)
        assert (ret is True)

        portf = UserPortfolio()
        portf.name = "Спекулятивный"
        portf.user = TestStrategy.user
        portf.save()

        TestStrategy.exch = UserExchange()
        TestStrategy.exch.user = TestStrategy.user
        TestStrategy.exch.name = settings.EXCHANGE_BYBIT
        TestStrategy.exch.default_portfolio = portf
        TestStrategy.exch.is_active = True
        TestStrategy.exch.save()

        pair1 = CoinPair()
        pair1.set_coins("BTC/USDT")
        pair1.save()

        pair2 = CoinPair()
        pair2.set_coins("ETH/USDT")
        pair2.save()

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def test_other(self):
        df = bybit.get_quotes_history("BTCUSDT",  "60", 200)

        df_ema = pta.ema(df['Close'], 8)
        df['ema'] = df_ema
        print(df)

    @staticmethod
    def _read_quotes(file_name) -> pd.DataFrame:
        df = pd.read_csv(file_name, sep=';')
        df.rename(columns={'<DATE>': 'DATE', '<TIME>': 'TIME', '<OPEN>': 'Open', '<HIGH>': 'High', '<LOW>': 'Low',
                           '<CLOSE>': 'Close', '<VOL>': 'Volume'}, inplace=True)
        df['DATE'] = df['DATE'].astype(str)
        df['TIME'] = df['TIME'].astype(str)
        # print(df.head, "\n", df.dtypes)
        df['DateTime'] = pd.to_datetime(df['DATE'] + ' ' + df['TIME'], format='%Y%m%d %H:%M')
        df = df.drop(['DATE', 'TIME'], axis=1)
        # Передвигаем колонку DateTime на первую позицию
        col = df.pop('DateTime')
        df.insert(0, col.name, col)
        df['Volume'] = pd.to_numeric(df['Volume'])
        return df

    def test_pump_dump(self):
        exch = UserExchange.objects.filter(name='bybit').first()
        quotes = self._read_quotes("C:\\projects\\exports\\ETH\\15m1.csv")
        pass

    # def test_algo_1(self):
    #     exch = UserExchange.objects.filter(name='bybit').first()
    #     quotes = self._read_quotes("C:\projects\exports\ETH\\15m1.csv")
    #     expert = ExpAlgo1(symbol="ETH/USDT",
    #                       exchange=exch,
    #                       timeframe=Timeframe.m15,
    #                       telegram_chat_id='480840630',
    #                       send_info_every_bar = True)
    #
    #     # required_history_bars = expert._required_history_bars()
    #     # expert.quotes = bybit.get_quotes_history(expert.bybit_symbol, expert.timeframe, required_history_bars + 1)
    #     # ts = pd.Timestamp('2023-06-19T13:45:00')
    #     # expert.simulate_mode = True
    #     # expert._handle_kline(ts, 1700, 1709, 1680, 1705, 10, True)
    #
    #     # expert.simulate_mode = True
    #     # expert.start()
    #     # while True:
    #     #     time.sleep(5)
    #
    #     # print(expert.result)
    #
    #     expert.telegram_chat_id = ""
    #     expert.log_decision_process = False
    #     expert.FEE_RATE_PRC = 0
    #     expert.simulate(quotes)
    #     print(expert.result)
    #
    # def test_ema_macd(self):
    #     exch = UserExchange.objects.filter(name='bybit').first()
    #     print("Чтение котировок с биржи")
    #     quotes = self._read_quotes("C:\projects\exports\ETH\\15m.csv")
    #     quotes_macd = self._read_quotes("C:\projects\exports\ETH\\30m.csv")
    #     # quotes = bybit.get_quotes_history("BTCUSDT", Timeframe.m15)
    #     # quotes_macd = bybit.get_quotes_history("BTCUSDT", Timeframe.m30)
    #
    #     # ichimoku = pta.ichimoku(quotes['High'], quotes['Low'], quotes['Close'])
    #     # print(ichimoku)
    #     # return
    #
    #     print("Запуск теста")
    #     expert = ema_macd.Expert("ETH/USDT",
    #                              exch,
    #                              timeframe=Timeframe.m15,
    #                              simulate_mode=True,
    #                              quotes=quotes_macd,
    #                              quotes_macd=quotes)
    #     expert.MACD_TIMEFRAME = Timeframe.m30
    #     expert.MA_PERIOD = 8
    #     # expert.MA_EQUAL_DEVIATION_PRC = 0.09
    #     # expert.MACD_EQUAL_DEVIATION_VAL = 3.0
    #     # expert.BARS_TO_DECIDE_IN = 1
    #     # expert.BARS_TO_DECIDE_OUT = 1
    #     expert.simulate()
    #     print(expert.result)
    #     # expert.handle_new_bar(datetime.datetime(2023,6,12,0,0,0), 25890, 25800, 25900, 25895)
    #
    #     return
    #
    #     start = datetime.datetime(2023, 1, 1, 0, 0, 0)
    #     end = datetime.datetime.now()
    #     df = bybit.get_quotes_history("BTCUSDT",  "60", 50)
    #     """
    #     Всго 50 значений
    #     По столбцу index в датафрейме: 0 - текущее, 49 - самое старое
    #     Отсортирован по дате, поэтому по индексу в массиве iloc[0] - самое старое, iloc[49] - текущее
    #     """
    #     # добавить в конец
    #     df.loc[len(df.index)] = [datetime.datetime(2023, 6, 12, 0, 0, 0), 100, 150, 50, 110]
    #     df_size = len(df.index)
    #     print(f"size = {df_size}")
    #     print(df.iloc[0])
    #     print(df.iloc[df_size-1])
    #     # удалить первую строку
    #     df = df.drop(df.index[0])
    #     df_size = len(df.index)
    #     print(f"size = {df_size}")
    #     print(df.iloc[0])
    #     print(df.iloc[df_size-1])
    #     return
    #
    #     s_close = df['Close']
    #     print(s_close)
    #     print("RSA")
    #     # [0] - текущая дата
    #     df_rsi = pta.rsi(s_close, length=14)
    #     print(df_rsi)
    #     print("MACD")
    #     # [0] - текущая дата
    #     df_macd = pta.macd(s_close)
    #     print(df_macd)
    #     print("ICHIMOKU")
    #     # [0] - текущая дата
    #     df_ich = pta.ichimoku(df['High'], df['Low'], df['Close'])
    #     print(df_ich)
    #     print("ALLIGATOR")
    #     # [0] - текущая дата
    #     # df_ich = pta.bill
    #     # print(df_ich)
    #     # print(result)
    #     # pta.rsi(df['close'], length=14)
    #
    # def test_rma(self):
    #     df = bybit.get_quotes_history("BTCUSDT", "60")
    #     exp_rma = ema_macd.Expert('BTC/USDT', df)
    #     # for bar in bars:
    #     #     exp_rma.handle_new_bar(bar)
    #
    #     print(exp_rma.result)
"""
https://www.mql5.com/ru/articles/11549
Линии индикатора рассчитываются по следующим формулам:

Челюсть аллигатора = SMMA (средняя цена, 13, 8)

Зубы аллигатора = SMA (средняя цена, 8, 5)

Губы аллигатора = SMMA (средняя цена, 5, 3)

Средняя цена = (максимум + минимум)/2

где:

SMMA — сглаженная скользящая средняя

Median price — медианная цена инструмента

High — цена максимума

Low — цена минимума

input int                InpJawsPeriod=13;               // Jaws period
input int                InpJawsShift=8;                 // Jaws shift
input int                InpTeethPeriod=8;               // Teeth period
input int                InpTeethShift=5;                // Teeth shift
input int                InpLipsPeriod=5;                // Lips period
input int                InpLipsShift=3;                 // Lips shift
input ENUM_MA_METHOD     InpMAMethod=MODE_SMMA;          // Moving average method
input ENUM_APPLIED_PRICE InpAppliedPrice=PRICE_MEDIAN;   // Applied price


ExtJawsHandle=iMA(NULL,0,InpJawsPeriod,0,InpMAMethod,InpAppliedPrice);
ExtTeethHandle=iMA(NULL,0,InpTeethPeriod,0,InpMAMethod,InpAppliedPrice);
ExtLipsHandle=iMA(NULL,0,InpLipsPeriod,0,InpMAMethod,InpAppliedPrice);
//--- bars minimum for calculation

"""