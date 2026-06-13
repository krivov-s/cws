from binance.spot import Spot

client = Spot()

# Get server timestamp
# print(client.time())
# # Get klines of BTCUSDT at 1m interval
# print(client.klines("BTCUSDT", "1m"))
# # Get last 10 klines of BNBUSDT at 1h interval
# print(client.klines("BNBUSDT", "1h", limit=10))

# API key/secret are required for user data endpoints
client = Spot(key='krpkEShxBKyGvSxj7uM0Ab7xd3jBfMJyV5snAKQMHHopOtcEpACq0tdVPWFxZfqT', secret='54vec9APAKTicoDMaV0g85mRWawCWtDgft1HnlfCSh1yUK8VKWIsn0Ec7sQ5FOaW')

# Get account and balance information
# print(client.account())

trades = client.get_orders('BTCUSDT')
print(trades)
# Post a new order
# params = {
#     'symbol': 'BTCUSDT',
#     'side': 'SELL',
#     'type': 'LIMIT',
#     'timeInForce': 'GTC',
#     'quantity': 0.002,
#     'price': 9500
# }

# response = client.new_order(**params)
# print(response)