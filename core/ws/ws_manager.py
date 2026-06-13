# import sys
# sys.path.append("libs")
import websocket
import threading
import time
import json
import gzip
#import hmac
import logging
logger = logging.getLogger(__name__)
from enum import Enum

class TimeFrame(Enum):
    TF_1s = 1
    TF_1m = 2
    TF_3m = 3
    TF_5m = 4
    TF_15m = 5
    TF_30m = 6
    TF_1h = 7
    TF_2h = 8
    TF_4h = 9
    TF_6h = 10
    TF_8h = 11
    TF_12h = 12
    TF_1d = 13
    TF_3d = 14
    TF_1w = 15
    TF_1M = 16

class WebSocketManager:
    """
    Базовый класс для установки и управление соединенем WebSocket
    """

    def __init__(self, ws_name, endpoint,
                 api_key=None, api_secret=None,
                 ping_interval=20, ping_timeout=10, retries=10,
                 restart_on_error=True, trace_logging=False):
        self.ws = None
        self.ws_name = ws_name
        self.endpoint = endpoint
        # self.callback = callback_function
        # Set API keys.
        self.api_key = api_key
        self.api_secret = api_secret

        if api_key:
            self.ws_name += " (Auth)"

        # Setup the callback directory following the format:
        #   {
        #       "topic_name": function
        #   }
        self.callback_directory = {}

        # Record the subscriptions made so that we can resubscribe if the WSS
        # connection is broken.
        self.subscriptions = []

        # Set ping settings.
        self.ping_interval = ping_interval
        self.ping_timeout = ping_timeout
        self.retries = retries

        # Other optional data handling settings.
        self.handle_error = restart_on_error

        # Enable websocket-client's trace logging for extra debug information
        # on the websocket connection, including the raw sent & recv messages
        # websocket.enableTrace(trace_logging)

        # Set initial state, initialize dictionary and connect.
        self._reset()
        self.attempting_connection = False
        self.exited = False

    #region ========== STATIC_METHODS ==========

    @staticmethod
    def is_ping_message(message):
        if type(message) == dict and message.get("ping"):
            # This is an unconventional ping message which looks like:
            # {"ping":1641489450001}
            return True
        else:
            return False

    @staticmethod
    def _are_connections_connected(active_connections):
        for connection in active_connections:
            if not connection.is_connected():
                return False
        return True

    #endregion

    #region ========== PUBLIC_METHODS ==========

    def is_connected(self):
        """
        Check weither websocked is connected
        """
        try:
            if self.ws.sock or not self.ws.sock.is_connected:
                return True
            else:
                return False
        except AttributeError:
            return False

    def run_forever(self):
        while(True):
            try:
                self.ws.run_forever(
                    ping_interval=self.ping_interval,
                    ping_timeout=self.ping_timeout
                    )
                # стандартному выходу не препятствуем
                break
            except Exception as ex:
                logger.error(f"Исключение в методе run_forever: {ex}. Перезапускаем ws.run_forever")
                self.ws.close()

    def connect(self):
        """
        Open websocket in a thread.
        """
        # print("CONNECTING...")

        def resubscribe_to_topics():
            if not self.subscriptions:
                # There are no subscriptions to resubscribe to, probably
                # because this is a brand new WSS initialisation so there was
                # no previous WSS connection.
                return
            for subscription_message in self.subscriptions:
                self.ws.send(subscription_message)

        self.attempting_connection = True

        # Attempt to connect for X seconds.
        retries = self.retries
        if retries == 0:
            infinitely_reconnect = True
        else:
            infinitely_reconnect = False
        while (infinitely_reconnect or retries > 0) and not self.is_connected():
            logger.info(f"WebSocket {self.ws_name} attempting connection...")
            self.ws = websocket.WebSocketApp(
                url=self.endpoint,
                on_message=lambda ws, msg: self._on_message(msg),
                on_close=self._on_close(),
                on_open=self._on_open(),
                on_ping=self._on_ping(),
                on_pong=self._on_pong(),
                on_error=lambda ws, err: self._on_error(err)
            )

            # Setup the thread running WebSocketApp.
            self.wst = threading.Thread(target=self.run_forever)

            # Configure as daemon; start.
            self.wst.daemon = True
            self.wst.start()

            retries -= 1
            time.sleep(1)

            # If connection was not successful, raise error.
            if not infinitely_reconnect and retries <= 0:
                self.exit()
                raise websocket.WebSocketTimeoutException(
                    f"WebSocket {self.ws_name} connection failed. Too many "
                    f"connection attempts. will no longer try to reconnect.")

        logger.info(f"WebSocket {self.ws_name} connected")

        # If given an api_key, authenticate.
        # if self.api_key and self.api_secret:
        #     self._auth()

        resubscribe_to_topics()

        self.attempting_connection = False

    def make_default_subscriptions(self):
        """
        Создание подписок по умолчанию. Метод переопределяется в дочерних классах, чтобы инициализировать подписки
        на топики с форматами конкретных бирж. Внутри методы должны вызывать метод WebSocketManager.subscribe,
        передав ему в параметры правильный формат топика.
        Следующим шагом внутри переопределенного метода может быть вызван метод
        WebSocketManager.set_topic_callback для добавления метода по обработке поступившего сообщения
        """
        pass

    def make_subscriptions(self, symbols: []):
        """
        Создание подписок для переданного набора символов. Метод переопределяется в дочерних классах,
        чтобы инициализировать подписки на топики с форматами конкретных бирж.
        Внутри методы должны вызывать метод WebSocketManager.subscribe, передав ему в параметры правильный формат топика.
        Следующим шагом внутри переопределенного метода может быть вызван метод
        WebSocketManager.set_topic_callback для добавления метода по обработке поступившего сообщения
        """
        pass

    def exit(self):
        """
        Closes the websocket connection.
        """
        logger.debug(f"WebSocket {self.ws_name} closes the websocket connection.")

        self.ws.close()
        while self.ws.sock:
            continue
        self.exited = True

    def subscribe(self, topic):
        """
        Formats and sends the subscription message, given a topic. Saves the
        provided callback function, to be called by incoming messages.
        """
        if not self.is_connected():
            raise Exception("Отсутствует соединение. Сначала необходимо вызвать метод connect")

        # Проверяем, вдруг уже такая подписка существует, в этом случае - ошибка
        subscription_message = json.dumps(topic, sort_keys=True, separators=(",", ":"))
        if self.subscriptions.count(subscription_message) > 0:
            raise Exception(f"Подписка на {subscription_message} уже существует!")

        ret = self.ws.send(subscription_message)
        self.subscriptions.append(subscription_message)

    def set_topic_callback(self, topic, callback_function):
        """
        Устанавливается обработчик для конкретного топика
        В подписке (при вызове метода subscribe) может быть много разных топиков,
        поэтому для каждого топика при необходимости устанавливается свой обработчик.
        Без установки обработчика будет вызван метод _on_message
        """
        topic_json = json.dumps(topic, sort_keys=True, separators=(",", ":"))
        # ===============================================================================================
        # В callback_directory все топики сохраняем в lowercase, чтобы потом не было приколов при поиске
        # В методах поиска тоже будем все конвертировать в lowercase
        # При этом в self.subscriptions case сохраняется в оригинальном виде, чтобы нормально прошел resubscribe
        topic_json = topic_json.lower()
        # ===============================================================================================
        self._check_callback_directory([topic_json])
        self.callback_directory[topic_json] = callback_function

    #endregion

    #region ========== PROTECTED_METHODS ==========
    def _on_open(self):
        """
        Log WS open.
        """
        # logger.debug(f"WebSocket {self.ws_name} opened.")
        logger.info(f"WebSocket {self.ws_name} opened. Соединение установлено.")

    def _on_message(self, message):
        """
        Разбор входящих сообщениях. Метод должен быть переопределен в подклассах.
        В зависимости от биржи в сообщении обозначение топика может отличаться, поэтому
        невозможно однозначно здесь, в базовом классе, идентифицировать какой callback нужно вызывать.
        """
        # self.callback(json.loads(message))
        # self.callback(message)
        pass

    def _on_ping(self):
        """
        Log WS open.
        """
        logger.debug(f"WebSocket {self.ws_name} on_ping received.")
        # print("on_ping received")
        # pass

    def _on_pong(self):
        """
        Log WS open.
        """
        logger.debug(f"WebSocket {self.ws_name} on_pong received.")
        # print("on_pong received")
        # pass

    def _on_error(self, error):
        """
        Exit on errors and raise exception, or attempt reconnect.
        """
        logger.debug(f"WebSocket {self.ws_name} on_error received. Error_type = {type(error).__name__}")
        if type(error).__name__ not in ["WebSocketConnectionClosedException",
                                        "ConnectionResetError",
                                        "WebSocketTimeoutException"]:
            # Raises errors not related to websocket disconnection.
            logger.debug(f"WebSocket {self.ws_name} error is not related to websocket disconnection. "
                         f"Will raise and exit.")
            self.exit()
            raise error

        if not self.exited:
            logger.error(f"WebSocket {self.ws_name} encountered error: {error}.")
            self.exit()

        # Reconnect.
        if self.handle_error and not self.attempting_connection:
            logger.error(f"WebSocket {self.ws_name} start reconnecting after error.")
            self._reset()
            self.connect()

    def _on_close(self):
        """
        Log WS close.
        """
        logger.debug(f"WebSocket {self.ws_name} closed.")

    def _reset(self):
        """
        Set state booleans and initialize dictionary.
        """
        self.exited = False
        self.auth = False
        self.data = {}

    # def _set_callback(self, topic, callback_function): #, private_websocket=False):
    #     # if not private_websocket:
    #     #     topic = self._conform_topic(topic)
    #     topic = json.dumps(topic, sort_keys=True, separators=(",", ":"))
    #     self.callback_directory[topic] = callback_function
    #
    def _get_callback(self, topic):
        # topic = self._conform_topic(topic)
        topic = json.dumps(topic, sort_keys=True, separators=(",", ":"))
        return self.callback_directory[topic.lower()]

    # def _pop_callback(self, topic):
    #     # topic = self._conform_topic(topic)
    #     topic = json.dumps(topic, sort_keys=True, separators=(",", ":"))
    #     self.callback_directory.pop(topic)
    #
    def _check_callback_directory(self, topics):
        for topic in topics:
            if topic.lower() in self.callback_directory:
                raise Exception(f"Callback на {topic} уже существует")

    #endregion

    # def _auth(self):
    #     """
    #     Authorize websocket connection.
    #     """
    #
    #     # Generate expires.
    #     expires = self._generate_timestamp() + 1000
    #
    #     # Generate signature.
    #     _val = f"GET/realtime{expires}"
    #     signature = str(hmac.new(
    #         bytes(self.api_secret, "utf-8"),
    #         bytes(_val, "utf-8"), digestmod="sha256"
    #     ).hexdigest())
    #
    #     # Authenticate with API.
    #     self.ws.send(
    #         json.dumps({
    #             "op": "auth",
    #             "args": [self.api_key, expires, signature]
    #         })
    #     )
    #
    # @staticmethod
    # def _generate_timestamp():
    #     """
    #     Return a millisecond integer timestamp.
    #     """
    #     return int(time.time() * 10 ** 3)
    #
    # def build_kline_topic(self, ticker: str, tf: TimeFrame):
    #     """
    #     Метод должен переопределяться в дочерних классах для формирования запроса на kline - подписку
    #     в соответствии с синтаксисом конкретной биржи
    #     """
    #     pass
    #
