import json
from .ws_manager import WebSocketManager
from core.redis.redis_global import set_quote as redis_set_quote
import logging
logger = logging.getLogger(__name__)


class WsOkx(WebSocketManager):
    def __init__(self, ws_name, endpoint="wss://ws.okx.com:8443/ws/v5/business",
                 api_key=None, api_secret=None,
                 ping_interval=20, ping_timeout=10, retries=10,
                 restart_on_error=True, trace_logging=False):
        super().__init__(ws_name, endpoint, api_key, api_secret,
                         ping_interval, ping_timeout, retries,
                         restart_on_error, trace_logging)

    def make_default_subscriptions(self):
        topic1 = {"channel": "candle30m", "instId": "CRO-USDT"}
        topic2 = {"channel": "candle30m", "instId": "ZKS-USDT"}
        topic_okx = {
            "op": "subscribe",
            "args": [topic1, topic2]
        }
        # self.set_topic_callback(topic1, self.handle_kline)
        # self.set_topic_callback(topic2, self.handle_kline)
        self.subscribe(topic_okx)

    def make_subscriptions(self, symbols: []):
        topics = []
        for symbol in symbols:
            symbol1 = symbol.replace("/", "-")
            topic1 = {"channel": "candle1D", "instId": symbol1}
            topics.append(topic1)
        request = {
            "op": "subscribe",
            "args": topics
            }
        self.subscribe(request)

    def _on_message(self, message):
        """
        Parse incoming messages from Okx
        """
        msg = json.loads(message)
        if 'event' in msg.keys():
            event = msg['event']
            if event == 'subscribe':
                logger.info(f"Успешно зарегистрирована подписка на топик {msg['arg']}")
            elif event == "error":
                logger.error(f"Ошибка подписки: {msg['msg']}")
        elif 'arg' in msg.keys():
            topic = msg['arg']
            try:
                callback = self._get_callback(topic)
                callback(msg)
            except KeyError:
                # callback не установлен - делаем обработку по-умолчанию
                token = topic['instId']
                # Удаляем дефис между монетами (во всех остальных биржах этого нет)
                token = str.replace(token, "-", "")
                quote = float(msg['data'][0][4])
                redis_set_quote(token, quote)
                # print(f"{token} = {quote}\n")
        else:
            print(msg)

    def handle_kline(self, message):
        print(message)
