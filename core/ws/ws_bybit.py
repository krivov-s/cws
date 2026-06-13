import json
from .ws_manager import WebSocketManager
from core.redis.redis_global import set_quote as redis_set_quote
import logging
logger = logging.getLogger(__name__)


class WsBybit(WebSocketManager):
    def __init__(self, ws_name, endpoint="wss://stream.bybit.com/v5/public/spot",
                 api_key=None, api_secret=None,
                 ping_interval=20, ping_timeout=10, retries=10,
                 restart_on_error=True, trace_logging=False):
        super().__init__(ws_name, endpoint, api_key, api_secret,
                         ping_interval, ping_timeout, retries,
                         restart_on_error, trace_logging)
        self.timeframe = "D"

    def make_default_subscriptions(self):
        topic1 = "kline.D.BTCUSDT"
        topic2 = "kline.240.ETHUSDT"
        topic_bybit = {
                "req_id": "10001",
                "op": "subscribe",
                "args": [
                    topic1,
                    topic2,
                    ]
                }
        self.set_topic_callback(topic1, self.handle_kline)
        # https://bybit-exchange.github.io/docs/v5/websocket/public/kline
        # self.set_topic_callback(topic2, self.handle_kline)
        self.subscribe(topic_bybit)


    def subscribe_with_callback(self, symbol: str, timeframe: str, callback):
        symbol = symbol.replace("/", "")
        topic = f"kline.{timeframe}.{symbol.upper()}"
        topic_bybit = {
                "req_id": "10001",
                "op": "subscribe",
                "args": [
                    topic
                    ]
                }
        self.set_topic_callback(topic, callback)
        self.subscribe(topic_bybit)


    def make_subscriptions(self, symbols: []):
        topics = []
        for symbol in symbols:
            symbol1 = symbol.replace("/", "")
            topics.append(f"kline.{self.timeframe}.{symbol1}")
        request = {
            "req_id": "10001",
            "op": "subscribe",
            "args": topics
            }
        self.subscribe(request)

    def _on_message(self, message):
        """
        Parse incoming messages from Bybit
        """
        msg = json.loads(message)
        if 'topic' in msg.keys():
            topic = msg['topic']
            try:
                callback = self._get_callback(topic)
                callback(msg)
            except KeyError:
                # callback не установлен - делаем обработку по-умолчанию
                words = topic.split(".")
                token = words[2]
                quote = float(msg['data'][0]['close'])
                redis_set_quote(token, quote)
        else:
            print(msg)

    def handle_kline(self, message):
        print(message)
