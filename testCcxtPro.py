import ccxt.pro as ccxtpro
from asyncio import run
# import ccxt
#
# exchange_class = getattr(ccxt, "bitget")
# ccxt_exch = exchange_class({
#     'apiKey': "bg_4e5d595178f9f61f8b52f4e5b714bd1f",
#     'secret': "79181d076e19ba12e8142b7784174ba369e9a2399f7ffdd1faaaaa6e35e933c2",
#     'password': "bgapipass"
# })
#
# ccxt_trades = ccxt_exch.fetch_my_trades("ZKJ/USDT")


async def ccxt_check_bitget_wallet_ws():
    exchange = ccxtpro.bitget({'apiKey': "bg_4e5d595178f9f61f8b52f4e5b714bd1f",
                               'secret': "79181d076e19ba12e8142b7784174ba369e9a2399f7ffdd1faaaaa6e35e933c2",
                               'password': "bgapipass"})
    params = {'instType': 'SPOT'}
    if exchange.has['watchBalance']:
        print("Ожидаем первичные данные....")
        while True:
            try:
                balance = exchange.watch_balance(params)
                await balance
                print("Первичные данные получены")
                break
            except Exception as e:
                print(e)

        print("Переходим в режим throttling")
        while True:
            print(exchange.iso8601(exchange.milliseconds()), exchange.balance)
            await exchange.sleep(1000)  # every 1000 ms
            # stop the loop on exception or leave it commented to retry
            # raise e
        print("Закрываемся")


async def ccxt_check_bitget_orderbook_ws():
    exchange = ccxtpro.bitget({'apiKey': "2LHEkjENWtXEj8WAcW",
                               'secret': "Vj943qRFYSUEIF2q1vlWzhYQj2cBNfQPQ9gz",
                               'password': "bgapipass"})
    if exchange.has['watchOrderBookForSymbols']:
        limit = 5
        symbol = "ETH/USDT"
        symbols = ["ETH/USDT", "BTC/USDT", "ZK/USDT", "XRP/USDT"]
        orderbook = await exchange.watch_order_book_for_symbols(symbols, limit)
        while True:
            try:
                # print(exchange.orderbooks[symbol])
                for symbol in symbols:
                    print(exchange.iso8601(exchange.milliseconds()), symbol, exchange.orderbooks[symbol]['asks'][0], exchange.orderbooks[symbol]['bids'][0])
                print("====================================")
                await exchange.sleep(1000)  # every 1000 ms
            except Exception as e:
                print(e)
    # await exchange.watch_order_book(symbol, limit=limit)
    # while True:
    #     print(exchange.orderbooks[symbol])
    #     await exchange.sleep(100)  # every 100 ms


async def main():
    exchange = ccxtpro.bybit({'newUpdates': False, 'apiKey': "2LHEkjENWtXEj8WAcW", 'secret': "Vj943qRFYSUEIF2q1vlWzhYQj2cBNfQPQ9gz"})

    if exchange.has['watchBalance']:
        while True:
            try:
                balance = await exchange.watch_orders()
                print(exchange.iso8601(exchange.milliseconds()), balance)
            except Exception as e:
                print(e)
                # stop the loop on exception or leave it commented to retry
                # raise e
    # while True:
    #     orderbook = await exchange.watch_order_book('STX/USDT')
    #     print(orderbook['asks'][0], orderbook['bids'][0])
    # await exchange.close()


# run(ccxt_check_bitget_orderbook_ws())
run(ccxt_check_bitget_wallet_ws())
