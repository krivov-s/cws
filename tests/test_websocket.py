import sys
sys.path.append("libs")
import time
from django.test import SimpleTestCase
from datetime import datetime
import keyboard
from pybit import spot
from core.ws.ws_manager import TimeFrame
from core.ws.ws_okx import WsOkx
from core.ws.ws_binance import WsBinance
# from libs.huobi.client.account import AccountClient
# from libs.huobi.constant.definition import AccountBalanceMode

class TestWebsocket(SimpleTestCase):
    dt_start = datetime(2022, 11, 10, 0, 0, 0, 0)
    dt_end = datetime(2022, 11, 23, 0, 0, 0, 0)
    ms_start = int(dt_start.timestamp()) * 1000
    ms_end = int(dt_end.timestamp()) * 1000

    # def __init__(self):
    #     bybit = spot.

    def setUp(self):
        # Установки запускаются перед каждым тестом
        # self.bybit.apikey = self.exchange_keys['bybit']['api_key']
        # self.bybit.secret = self.exchange_keys['bybit']['secret_key']
        pass

    def tearDown(self):
        # Очистка после каждого метода
        pass

#     def test_binance(self):
#         binance = WsBinance("bs_1")
#         binance.connect()
#         topic = binance.build_kline_topic(['BTCUSDT', 'ETHBTC'],TimeFrame.TF_1h)
#
#         def handle_kline(message) -> None:
#             print(message)
#
#         binance.set_topic_callback(topic2, handle_kline)
#         binance.subscribe(topic_okx)
#
#         while True:  # making a loop
#             time.sleep(0.1)
#
#     def test_okx(self):
#         okx = WsOkx("okx_1")
#         okx.connect()
#         topic1 = {"channel": "candle30m","instId": "BTC-USDT"}
#         topic2 = {"channel": "candle1m","instId": "ETH-USDT"}
#         topic_okx = {
#             "op": "subscribe",
#             "args": [topic1, topic2]
#         }
#
#         def handle_kline(message) -> None:
#             print(message)
#
#         okx.set_topic_callback(topic2, handle_kline)
#         okx.subscribe(topic_okx)
#
#         while True:  # making a loop
#             time.sleep(0.1)
#
#     def test_huobi(self):
#         account_client = AccountClient(api_key="f7af2c3f-5d460c92-0888c1ce-vftwcr5tnh",
#                                        secret_key="12a40d99-61ba1507-39a3a5b4-1eb69",
#                                        init_log=True)
#         # account_client.sub_account_update(AccountBalanceMode.TOTAL, callback)
#         account_client.sub_account_update(AccountBalanceMode.BALANCE, self.huobi_callback)
#         while True:  # making a loop
#             try:  # used try so that if user pressed other than the given key error will not be shown
#                 if keyboard.is_pressed('q'):  # if key 'q' is pressed
#                     print('You Pressed A Key!')
#                     break  # finishing the loop
#             except:
#                 break  # if user pressed a key other than the given key the loop will break
#
#     def test_bybit(self):
#         bybit_spot = spot.WebSocket(
#             test=False,
#             api_key="2LHEkjENWtXEj8WAcW",
#             api_secret="Vj943qRFYSUEIF2q1vlWzhYQj2cBNfQPQ9gz",
#         )
# #        bybit_spot.depth_v2_stream(self.handle_orderbook, "BTCUSDT")
#         bybit_spot._ws_private_subscribe('order',self.handle_orderbook)
#             # .subscribe(topic='order', callback=self.bybit_order_callback)
#         while True:  # making a loop
#             try:  # used try so that if user pressed other than the given key error will not be shown
#                 if keyboard.is_pressed('q'):  # if key 'q' is pressed
#                     print('You Pressed A Key!')
#                     break  # finishing the loop
#             except:
#                 break  # if user pressed a key other than the given key the loop will break
#
#     def bybit_order_callback(self, message):
#         print(message)
#
#     def huobi_callback(self, account_change_event):
#         account_change_event.print_object()
#         print()
#
#     def handle_orderbook(self, message):
#         # I will be called every time there is new orderbook data!
#         print(message)
#         orderbook_data = message["data"]
#
#     def test_huobi_account(self):
#         pass
#
#
#     def test_something_that_will_fail(self):
#         # self.assertTrue(False)
#         pass
