import os, django

import keyboard

# ================================================================
# Инициализируем модули django
# ================================================================
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
django.setup()
# ================================================================

import time
import core.ws.ws_binance as ws_binance
import core.ws.ws_okx as ws_okx
import logging
logging.basicConfig(level=logging.DEBUG)
console = logging.StreamHandler()
console.setLevel(logging.DEBUG)
# set a format which is simpler for console use
# formatter = logging.Formatter('%(name)-12s: %(levelname)-8s %(message)s')
# console.setFormatter(formatter)
# add the handler to the root logger
logging.getLogger('').addHandler(console)

logger = logging.getLogger(__name__)

def handle_message(message):
    # print("general")
    print(message)


def handle_kline(message):
    print("kline")
    print(message)


class CTest:
    def meth1(self):
        print("CTest.meth1")

    def meth2(self):
        print("calling CTest.meth1 from meth2")
        self.meth1()


class CTestChild(CTest):
    def meth1(self):
        print("CTestChild.meth1 !!!")


def main():
    binance = ws_binance.WsBinance("binance_1")
    binance.connect()
    print("Спим 3 сек после binance...")
    time.sleep(3)
    if binance.is_connected():
        print("Соединение установлено. Подписываемся на события.")
        binance.make_default_subscriptions()
    else:
        print("Еще не произошел коннект")

    okx = ws_okx.WsOkx("okx_1")
    okx.connect()
    print("Спим 3 сек после okx...")
    time.sleep(3)
    okx.make_default_subscriptions()

    while True:  # making a loop
        try:  # used try so that if user pressed other than the given key error will not be shown
            if keyboard.is_pressed('q'):  # if key 'q' is pressed
                print('You Pressed A Key!')
                break  # finishing the loop
        except:
            break  # if user pressed a key other than the given key the loop will break

    # c = CTestChild()
    # c.meth2()

    # bybit = ws_bybit.WsBybit("bybit_1","wss://stream.bybit.com/v5/public/spot")
    # bybit.connect()
    # bybit.make_default_subscriptions()

    # wss://ws.okx.com:8443/ws/v5/public

    # huobi = ws_huobi.WsHuobi("huobi_1", "wss://api.huobi.pro/ws")
    # huobi.connect()
    # huobi.make_default_subscriptions()
    # topic_huobi = {
    #     "id": "kline_1",
    #     "sub": "market.btcusdt.kline.1min"
    #     }
    # huobi.subscribe(topic_huobi)
    #
    # ws_binance = wsm.WsBinance("binance_1", "wss://stream.binance.com:9443/ws")
    # ws_binance.connect()
    # topic_binance = {
    #     "method": "SUBSCRIBE",
    #     "params":[
    #         "btcusdt@kline_1m",
    #         "jasmyusdt@kline_1m"
    #         ],
    #     "id": 1
    #     }
    #
    # ws_binance.subscribe(topic_binance,handle_kline)

    # okx = ws_okx.WsOkx("okx_1", "wss://ws.okx.com:8443/ws/v5/public")
    # okx.connect()
    # topic1 = {"channel": "candle30m","instId": "BTC-USDT"}
    # topic2 = {"channel": "candle1m","instId": "LTC-USDT "}
    # topic_okx = {
    #     "op": "subscribe",
    #     "args": [topic1, topic2]
    # }
    # okx.set_topic_callback(topic2, handle_kline)
    # okx.subscribe(topic_okx)

    # while True:  # making a loop
    #     time.sleep(0.1)
        # try:  # used try so that if user pressed other than the given key error will not be shown
        #     if keyboard.is_pressed('q'):  # if key 'q' is pressed
        #         print('You Pressed A Key!')
        #         break  # finishing the loop
        # except:
        #     break  # if user pressed a key other than the given key the loop will break

# import keyboard
# # import pybit
# # from pybit import spot
# #
# # import libs.huobi
# # from libs.huobi.client.account import AccountClient
# # from libs.huobi.constant.definition import AccountBalanceMode
#


# def test_bybit():
#     ws_spot = spot.WebSocket(
#         test=False,
#         api_key="2LHEkjENWtXEj8WAcW",
#         api_secret="Vj943qRFYSUEIF2q1vlWzhYQj2cBNfQPQ9gz",
#     )
# #        bybit_spot.depth_v2_stream(self.handle_orderbook, "BTCUSDT")
#     # ws_spot.execution_report_stream(handle_message)
#     # wss://stream.bybit.com/v5/private
#     # spot.PRIVATE_WSS = "wss://{SUBDOMAIN}.{DOMAIN}.com/v5/private"
#     # PRIVATE_WSS =
#     ws_spot.kline_v2_stream()
#     ws_spot.custom_topic_stream("order", handle_message_order, pybit.spot.PRIVATE_WSS)
#     ws_spot.custom_topic_stream("execution", handle_message_execution, pybit.spot.PRIVATE_WSS)
#     # ws_spot._ws_private_subscribe('order', handle_message)
#         # .subscribe(topic='order', callback=self.bybit_order_callback)
#     while True:  # making a loop
#         try:  # used try so that if user pressed other than the given key error will not be shown
#             if keyboard.is_pressed('q'):  # if key 'q' is pressed
#                 print('You Pressed A Key!')
#                 break  # finishing the loop
#         except:
#             break  # if user pressed a key other than the given key the loop will break
#
#
# def handle_message_order(message):
#     print("handle_order")
#     print(message)
#
#
# def handle_message_execution(message):
#     print("handle_execution")
#     print(message)
#

if __name__ == "__main__":
    main()

