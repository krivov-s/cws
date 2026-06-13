from django.test import TestCase
from django.test import SimpleTestCase
from django.conf import settings
from datetime import datetime, timedelta, timezone, time
import ccxt
import core.common.bybit as bybit_lib
# import pybit
# import pybit.unified_trading as bybit_api
from core.common import trade_logic
from core.common import bybit_http_mgr
# from core.common import bybit

class TestExchanges(SimpleTestCase):
    exchange_keys = {
        # 'okx': {
        #     'api_key': "601cd685-ae46-435c-8b31-e1b27d959b9e",
        #     'secret_key': "A743EFA7253DC8CD39C5CFCE4E7B9B42",
        #     'passwd': "Qazxsw15665&",
        #     'hostname': "www.okx.cab",
        #     'is_active': False
        # },
        'bybit': {
            'api_key': "AMNZs5gLPAUcNrSwtk",  # "vZNyU0E1Yr8NzH3F3V",
            'secret_key': "OZlJdMYTGn0xdZveufHW29w7EqP4h3rkS8jx",  # "Ygc6usNjdHZt4dA0owLQ51Vakp0CGOrAnoLL",
            'passwd': "",
            'hostname': "",
            'is_active': True
        },
        # 'binance': {
        #     'api_key': "krpkEShxBKyGvSxj7uM0Ab7xd3jBfMJyV5snAKQMHHopOtcEpACq0tdVPWFxZfqT",
        #     'secret_key': "54vec9APAKTicoDMaV0g85mRWawCWtDgft1HnlfCSh1yUK8VKWIsn0Ec7sQ5FOaW",
        #     'passwd': "",
        #     'hostname': "",
        #     'is_active': True
        # },
        'huobi': {
            'api_key': "0eedc85f-248e2a5f-ed2htwf5tf-c21c7",
            'secret_key': "4a7940b3-4fe1e90e-b9d04d4a-161a7",
            'passwd': "",
            'hostname': "",
            'is_active': True
        },
    }
    bybit = ccxt.bybit({
        'apiKey': exchange_keys['bybit']['api_key'],
        'secret': exchange_keys['bybit']['secret_key'],
        'password': exchange_keys['bybit']['passwd'],
        })
    huobi = ccxt.huobi({
        'apiKey': exchange_keys['huobi']['api_key'],
        'secret': exchange_keys['huobi']['secret_key'],
        'password': exchange_keys['huobi']['passwd'],
        })
    # okx = ccxt.okx({
    #     'apiKey': exchange_keys['okx']['api_key'],
    #     'secret': exchange_keys['okx']['secret_key'],
    #     'password': exchange_keys['okx']['passwd'],
    #     'hostname': exchange_keys['okx']['hostname'],
    #     })
    # binance = ccxt.binance({
    #     'apiKey': exchange_keys['binance']['api_key'],
    #     'secret': exchange_keys['binance']['secret_key'],
    #     'password': exchange_keys['binance']['passwd'],
    #     })

    dt_start = datetime.now() - timedelta(days=29)
    dt_end = datetime.now()
    ms_start = int(dt_start.timestamp()) * 1000
    ms_end = int(dt_end.timestamp()) * 1000

    def setUp(self):
        # Установки запускаются перед каждым тестом
        # self.bybit.apikey = self.exchange_keys['bybit']['api_key']
        # self.bybit.secret = self.exchange_keys['bybit']['secret_key']
        pass

    def tearDown(self):
        # Очистка после каждого метода
        pass

    def test_public_features(self):
        bybit = ccxt.bybit()
        self.check_public(bybit)
        huobi = ccxt.huobi()
        self.check_public(huobi)
        binance = ccxt.binance()
        self.check_public(binance)

    def test_private_features(self):
        # self.check_private(self.bybit)
        self.check_private(self.huobi)


    def test_bybit_api(self):
        tickets = bybit_lib.get_instruments()
        self.assertTrue(tickets is not None)
        bybit  = bybit_http_mgr.BybitHttpManager()
        bybit.api_key = self.exchange_keys['bybit']['api_key']
        bybit.api_secret = self.exchange_keys['bybit']['secret_key']
        bybit.endpoint = "https://api.bybit.com"
        orders = bybit.get_trades(category="spot", start_time=self.ms_start)
        self.assertTrue(orders is not None)
        self.assertTrue(len(orders) > 0)
        orders = orders['result']['list']
        # orders = trade_logic.sort_trades_dictionary(orders, sort_field='updatedTime')
        if len(orders) > 0:
            for order in orders:
                print(order)

        # api_trade = bybit_api.TradeHTTP()
        # api_trade.api_key = self.exchange_keys['bybit']['api_key']
        # api_trade.api_secret = self.exchange_keys['bybit']['secret_key']
        # orders = api_trade.get_order_history(category="spot", start_time=self.ms_start)
        # self.assertTrue(orders is not None)
        # self.assertTrue(len(orders) > 0)
        # orders = trade_logic.sort_trades_dictionary(trades=orders, sort_field='updatedTime')
        # orders = orders['result']['list']
        # orders = trade_logic.sort_trades_dictionary(orders, sort_field='updatedTime')
        # for order in orders:
        #     print(order)


    def check_public(self, exchange):
        # Очистка после каждого метода
        markets = exchange.load_markets()
        self.assertTrue(markets is not None)
        self.assertTrue(len(markets) > 0)
        self.assertEquals("BTC/USDT", markets['BTC/USDT']['symbol'])

    def check_private(self, exchange):
        ccxt_trades = exchange.fetch_my_trades(since=self.ms_start)
        self.assertTrue(ccxt_trades is not None)
        # ccxt_trades = exchange.fetch_orders(since=self.ms_start)
        # ccxt_trades = exchange.fetch_my_trades(since=self.ms_start, symbol='JASMY/USDT')
        # self.assertTrue(ccxt_trades is not None)
        # self.assertTrue(len(ccxt_trades) > 0)


    # def test_depositst(self):
    #     depo = self.bybit.fetch_deposits()
    #     print(f"bybit depos count = {len(depo)}")
    #
    # def test_withdrawals(self):
    #     params = {"startTime": self.ms_start, "endTime": self.ms_end}
    #     wdrv = self.bybit.fetch_withdrawals(params=params)
    #     print(f"bybit withdrawal count = {len(wdrv)}")
    #     params = {"startTime": self.ms_start-1000, "endTime": self.ms_end-1000}
    #     wdrv = self.bybit.fetch_withdrawals(params=params)
    #     print(f"bybit withdrawal count = {len(wdrv)}")
    #     self.print_withdrawals(wdrv)
    #     wdrv = self.huobi.fetch_withdrawals()
    #     print(f"huobi withdrawal count = {len(wdrv)}")
    #     self.print_withdrawals(wdrv)
    #     wdrv = self.okx.fetch_withdrawals()
    #     print(f"okx withdrawal count = {len(wdrv)}")
    #     self.print_withdrawals(wdrv)
    #
    # def test_orders(self):
    #     # params = {"startTime": self.ms_start, "endTime": self.ms_end}
    #     # orders = self.bybit.fetch_orders(params=params)
    #     # self._print_has("bybit",self.bybit)
    #     # self._print_has("okx",self.okx)
    #     # self._print_has("huobi",self.huobi)
    #
    #     params = {"startTime": self.ms_start, "endTime": self.ms_end}
    #     # orders = self.huobi.fetch_orders(symbol="BTC/USDC", since=self.ms_start, params=params),
    #     # print(f"Кол-во ордеров: {len(orders)}")
    #     # orders = self.huobi.fetch_my_trades(since=self.ms_start, params=params) #symbol="BTC/USDC",
    #     # print(f"Huobi: кол-во трейдов: {len(orders)}")
    #     # orders = self.huobi.fetch_orders(symbol="USDC/USDT", since=self.ms_start, params=params) #symbol="BTC/USDC",
    #     # print(f"Huobi: кол-во ордеров: {len(orders)}")
    #     # orders = self.binance.fetch_my_trades(symbol='BTCUSDT') #symbol="BTC/USDC",
    #     # orders = self.binance.fetch_orders(symbol='BTCUSDT')
    #     # print(f"Binance: кол-во трейдов: {len(orders)}")
    #     # orders = self.bybit.fetch_my_trades(symbol="BTC/USDT", since=self.ms_start, params=params) ,
    #     # print(f"bybit: кол-во трейдов: {len(orders)}")
    #     # orders = self.bybit.fetch_open_orders(since=self.ms_start, params=params) #symbol="BTC/USDT",
    #     # print(f"bybit: кол-во открытых ордеров: {len(orders)}")
    #     # orders = self.bybit.fetch_closed_orders(symbol="BTC/USDT", since=self.ms_start, params=params) #symbol="BTC/USDT",
    #     # print(f"bybit: кол-во закрытых ордеров: {len(orders)}")

    def _print_has(self, exch_name, exch_obj):
        print(f"{exch_name} : fetchOrders={exch_obj.has['fetchOrders']}, fetchOpenOrders={exch_obj.has['fetchOpenOrders']}, fetchClosedOrders={exch_obj.has['fetchClosedOrders']}")

    def print_withdrawals(self, wdrv):
        for w in wdrv:
            print(f"{w['currency']} {w['amount']} date={w['datetime']}")

    def test_something_that_will_fail(self):
        # self.assertTrue(False)
        pass

    import requests
    import json

    # def retrieve_bybit_positions(api_key, api_secret):
    #     """
    #     This function retrieves the positions of a user's Bybit account using the Bybit V3 API.
    #
    #     Parameters:
    #     api_key (str): The user's Bybit API key
    #     api_secret (str): The user's Bybit API secret
    #
    #     Returns:
    #     dict: A dictionary containing the user's positions
    #     """
    #     try:
    #         # Define the API endpoint and headers
    #         endpoint = "https://api.bybit.com/v2/private/position/list"
    #         headers = {
    #             "Content-Type": "application/json",
    #             "api-key": api_key,
    #             "api-signature": "",
    #             "api-expires": ""
    #         }
    #
    #         # Define the request parameters
    #         params = {
    #             "symbol": "BTCUSDT"
    #         }
    #
    #         # Generate the signature and expiration time
    #         expires = int(time.time()) + 10
    #         signature = generate_signature(api_secret, "GET", endpoint, expires)
    #         headers["api-signature"] = signature
    #         headers["api-expires"] = str(expires)
    #
    #         # Send the request and parse the response
    #         response = requests.get(endpoint, headers=headers, params=params)
    #         response_json = json.loads(response.text)
    #
    #         # Check if the response was successful
    #         if response_json["ret_code"] != 0:
    #             raise ValueError(response_json["ret_msg"])
    #
    #         # Extract and return the positions
    #         positions = response_json["result"]
    #         return positions
    #     except Exception as e:
    #         # Log the error
    #         print(f"Error: {e}")
    #         return {}