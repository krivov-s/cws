from sys import platform
import signal
from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['trade_expert']
from logging import config
config.dictConfig(settings.LOGGING)

from django.core.management.base import BaseCommand
from core.redis import redis_global as redis_server
from core.models import UserExchange
from tgbot.models import TelegramUser
from common_lib import security
# from trading.experts import ExpAlgo1
from trading.experts.base import Timeframe
import time
# import json
# from core.redis.redis_helpers import RMessagePriceChange
# from tgbot.models import TelegramUser
# from decimal import *
# from common_lib import errors

# from core.models import UserExchange
# from django.contrib.auth.models import User
# import datetime
# import core.common.exch_lib as exch_lib
# import core.common.db_lib as db_lib
# from core.common import trade_logic
# from core.common import bybit
# from ccxt import BadSymbol
# from django.db import transaction
# from django.common_lib import timezone

import logging
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Торговый робот/эксперт"

    def __init__(self):
        super().__init__()

        self.stop_processing = False

        self.username = "svk"
        self.password = "svk"
        self.algoclass = "ExpAlgo1"
        self.symbol = "ETH/USDT"
        self.timeframe = Timeframe.m15

        self.user = None
        self.exchange = None
        self.tg_user = None

    def add_arguments(self, parser):
        parser.add_argument('-u', '--username', type=str,
                            help=u'Имя пользователя, для которого запускается робот', default="svk")
        parser.add_argument('-p', '--password', type=str,
                            help=u'Пароль пользователя, для которого запускается робот', default="")
        parser.add_argument('-a', '--algoclass', type=str,
                            help=u'Название алгоритма (имя класса, реализующего алгоритм)', default="ExpAlgo1")
        parser.add_argument('-s', '--symbol', type=str,
                            help=u'Символ (торговая пара) для запуска робота', default="ETH/USDT")
        parser.add_argument('-t', '--timeframe', type=str,
                            help=u'Таймфрейм для запуска робота', default=Timeframe.m15)

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return

        self.username = options['username']
        self.password = options['password']
        self.algoclass = options['algoclass']
        self.symbol = options['symbol']
        self.timeframe = options['timeframe']

        if len(self.algoclass) <= 0:
            logger.error(f"Не задано имя класса, реализующего алгоритм")
            return

        result, self.user = security.check_create_user(self.username, self.password, force_create=False)
        if result is not True:
            logger.error(f"Ошибка аутентификации пользователя: {self.user}")
            return

        result, self.tg_user = TelegramUser.find_telegram_user_by_django_user_id(self.user.id)
        if result is not True:
            logger.error(f"Пользователь {self.username} не зарегистрирован как telegram - пользователь")
            return

        if len(self.tg_user.chat_id) == 0:
            logger.error(f"У пользователя {self.username} не установлен chat_id чата с системным ботом")
            return

        result, self.exchange = UserExchange.find_exchange_for_user(self.user.id, settings.EXCHANGE_BYBIT)
        if result is not True:
            logger.error(f"Не удалось получить биржу {settings.EXCHANGE_BYBIT} "
                         f"для пользователя {self.username}: {self.exchange}")
            return

        msg = f"Запуск торгового робота/эксперта {self.symbol} таймфрейм {self.timeframe}"
        logger.info(msg)
        redis_server.push_msg_to_telegram_queue(msg, self.tg_user.chat_id)
        expert = None
        try:
            self.setup_linux_signals()

            # expert = locals()[self.algo_class]()
            CExpert = globals()[self.algoclass]
            expert = CExpert( symbol=self.symbol,
                              exchange=self.exchange,
                              timeframe=self.timeframe,
                              telegram_chat_id=self.tg_user.chat_id,
                              send_info_every_bar=True)
            # expert = ExpAlgo1(symbol=self.symbol,
            #                   exchange=self.exchange,
            #                   timeframe=self.timeframe,
            #                   telegram_chat_id=self.tg_user.chat_id,
            #                   send_info_every_bar=True)
            expert.__simulate_mode = True  # TODO: это времянка!!! удалить при запуске в боевой режим
            expert.start()
            while True:
                # Пауза на то кол-во секунд, которое нужно чтобы с предыдущего вызова прошло не менее self.interval сек.
                # При этом мониторим redis server, возможно придет команда на останоку работы
                stop_working = False
                if redis_server.is_system_state_running() is False:
                    logger.info(f"Получена общесистемная команда на остановку")
                    break

                # Получен сигнал от linux о необходимости остановить обработку
                if self.stop_processing is True:
                    break

                # Цикл на кол-во секунд в установленном интервале опроса,
                # каждую секунду проверяем не нужно ли завершить поток и выйти
                # Спим секунду
                time.sleep(1)
            expert.stop()
            expert = None
            msg = f"Торговый робот/советник остановлен"
            logger.info(msg)
        except KeyboardInterrupt:
            msg = "Получена команда на остановку робота/советника от пользователя (Ctrl-C)"
            logger.info(msg)
        except BaseException as ex:
            msg = str(type(ex).__name__)
            if str(ex) != "":
                msg = msg + ":" + str(ex)
            logger.error(f"Процесс завершается: {msg}", exc_info=True)
            msg = f"АВАРИЙНОЕ ЗАВЕРШЕНИЕ РОБОТА: {msg}"

        if expert is not None:
            expert.stop()
        time.sleep(1)

        redis_server.push_msg_to_telegram_queue(msg, self.tg_user.chat_id)

    def signal_exit(self, sig, frame):
        logger.info(f'Получен сигнал на остановку: {sig}')
        self.stop_processing = True

    def setup_linux_signals(self):
        if platform == "linux" or platform == "linux2":
            logger.info("Платформа linux. Устанавливаем обработчики сигналов для выхода.")
            # signal.signal(signal.SIGINT, signal_exit)
            signal.signal(signal.SIGTERM, self.signal_exit)
            signal.signal(signal.SIGQUIT, self.signal_exit)
