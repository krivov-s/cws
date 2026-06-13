import json
from .ws_manager import WebSocketManager
from .ws_manager import TimeFrame
from core.redis.redis_global import set_quote as redis_set_quote
import logging
logger = logging.getLogger(__name__)

"""
"""

class WsBinance(WebSocketManager):
    """
    Установка и управление соединенем WebSocket с Binance.
    Пока - просто для получения котировок.
    На перспективу - можно получать оповещения об изменениях в кошельках пользователя.
    https://binance-docs.github.io/apidocs/spot/en/#user-data-streams
    На этой основе можно делать опрос и получение сделок.

    Проблема у Binance в том, что нельзя одним запросом получить все сделки по всем монетам
    Обязательно нужно указывать торговую пару. А в случае получения уведомления об изменении баланса
    можно ограниченным числом запросов получить совершенные сделки.
    """

    # Связка между таймфреймом и его символьным представлением для конкретной биржи
    timeframes = {}

    def __init__(self, ws_name, endpoint="wss://data-stream.binance.com/ws",
                 api_key=None, api_secret=None,
                 ping_interval=20, ping_timeout=10, retries=10,
                 restart_on_error=True, trace_logging=False):
        super().__init__(ws_name, endpoint, api_key, api_secret,
                         ping_interval, ping_timeout, retries,
                         restart_on_error, trace_logging)
        # Инициализируем поддерживаемые таймфреймы
        self.timeframes[TimeFrame.TF_1m] = '1m'
        self.timeframes[TimeFrame.TF_5m] = '5m'
        self.timeframes[TimeFrame.TF_15m] = '15m'
        self.timeframes[TimeFrame.TF_30m] = '30m'
        self.timeframes[TimeFrame.TF_1h] = '1h'
        self.timeframes[TimeFrame.TF_4h] = '4h'
        self.timeframes[TimeFrame.TF_1d] = '1d'
        self.timeframes[TimeFrame.TF_1w] = '1w'
        self.timeframes[TimeFrame.TF_1M] = '1M'

    def build_kline_topic(self, tickers: [], tf: TimeFrame, request_id="1"):
        """
        Метод формирования запроса на подписку kline в соответствии с синтаксисом Binance
        Метод позволяет одновременно подписаться на несколько символов в заданном таймфрейме
        @param tickers Массив тикеров (например ['BTCUSDT','ETHBTC']) на цены которых оформляется подписка
        @param tf Таймфрейм, из числа определенных в классе TimeFrame
        @param request_id Идентификатор запроса (подписки) - должен быть уникальным в текущей сессии с Binance
        """
        topic_binance = {
            "method": "SUBSCRIBE",
            "params": [],
            "id": 1
            }
        for ticker in tickers:
            topic_binance["params"].append(f"{ticker}@kline_{self.timeframes[tf]}")

        return topic_binance

    def make_default_subscriptions(self):
        # ====================================================
        # ВАЖНО! В binance все топики должны быть lowercase!!!
        # ====================================================
        topic1 = "btcusdt@kline_1m"
        topic2 = "ethusdt@kline_1m"
        topic_binance = {
            "method": "SUBSCRIBE",
            "params": [topic1, topic2],
            "id": 1
        }
        # https://binance-docs.github.io/apidocs/spot/en/#trade-streams
        # self.set_topic_callback(topic1, self.handle_kline)
        # self.set_topic_callback(topic2, self.handle_kline)
        self.subscribe(topic_binance)

    def make_subscriptions(self, symbols: []):
        topics = []
        for symbol in symbols:
            symbol1 = symbol.replace("/", "").lower()
            topics.append(f"{symbol1}@kline_1d")
        request = {
            "method": "SUBSCRIBE",
            "params": topics,
            "id": 1
            }
        self.subscribe(request)

    def _on_message(self, message):
        """
        Parse incoming messages from binance
        """
        msg = json.loads(message)
        if 'result' in msg.keys() and 'id' in msg.keys():
            result = msg['result']
            if result is None or len(result) == 0:
                logger.info(f"Успешно зарегистрирована подписка на топик c id = {msg['id']}")
            else:
                logger.error(f"Ошибка подписки на топик c id = {msg['id']}: {result}")
        elif 'e' in msg.keys():
            event_type = msg['e']
            if event_type == 'kline':
                self.handle_kline(msg)
        else:
            print(msg)

    def handle_kline(self, msg):
        symbol = msg['s']
        kline = msg['k']
        topic = symbol + '@' + kline['i']
        try:
            callback = self._get_callback(topic.lower())
            callback(msg)
        except KeyError:
            # callback не установлен - делаем обработку по-умолчанию
            quote = float(kline['c'])
            redis_set_quote(symbol, quote)
            # print(f"{symbol} = {quote}\n")
