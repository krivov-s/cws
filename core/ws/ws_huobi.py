import json
from .ws_manager import WebSocketManager
from core.redis.redis_global import set_quote as redis_set_quote
import logging
logger = logging.getLogger(__name__)


class WsHuobi(WebSocketManager):
    def __init__(self, ws_name, endpoint="wss://api-aws.huobi.pro/ws", # "wss://api.huobi.pro/ws",
                 api_key=None, api_secret=None,
                 ping_interval=20, ping_timeout=10, retries=10,
                 restart_on_error=True, trace_logging=False):
        super().__init__(ws_name, endpoint, api_key, api_secret,
                         ping_interval, ping_timeout, retries,
                         restart_on_error, trace_logging)

    def make_default_subscriptions(self):
        topic_huobi = {
            "id": "kline_1",
            "sub": "market.btcusdt.kline.1day"
            }
        # https://huobiapi.github.io/docs/spot/v1/en/#market-candlestick
        # self.set_topic_callback(topic1, self.handle_kline)
        # self.set_topic_callback(topic2, self.handle_kline)
        self.subscribe(topic_huobi)

    def make_subscriptions(self, symbols: []):
        for symbol in symbols:
            symbol1 = symbol.replace("/", "")
            topic = {
                "id": "kline_1",
                "sub": f"market.{symbol1}.kline.1day"
            }
            self.subscribe(topic)

    def _on_message(self, message):
        """
        Parse incoming messages from Okx
        """
        msg = json.loads(message)
        if 'subbed' in msg.keys() and 'status' in msg.keys():
            # Пришло сообщение о итогах регистрации подписки
            topic = msg['subbed']
            status = msg['status']
            if status == 'ok':
                logger.info(f"Успешно зарегистрирована подписка на топик {topic}")
            else:
                logger.error(f"Ошибка подписки: {status}")
        elif 'ch' in msg.keys():
            topic = msg['ch']
            try:
                callback = self._get_callback(topic)
                callback(msg)
            except KeyError:
                words = topic.split(".")
                if len(words) == 4:
                    # callback не установлен - делаем обработку по-умолчанию
                    # Стандартный формат топика, например market.ethbtc.kline.1min
                    token = words[1]
                    quote = msg['tick']['close']
                    print('set redis quote')
                    redis_set_quote(token, quote)
                else:
                    logger.error(f"Неизвестный формат топика: {topic}")
        else:
            print(msg)

    def handle_kline(self, message):
        print(message)
