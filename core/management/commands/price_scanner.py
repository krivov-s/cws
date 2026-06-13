from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['price_scanner']
from logging import config
config.dictConfig(settings.LOGGING)

import json
import time
from django.core.management.base import BaseCommand
from core.redis import redis_global as redis_server
from core.redis.redis_helpers import RMessagePriceChange
from core.models import Deal
from tgbot.models import TelegramUser
from decimal import *
from common_lib import errors
from core.common.linux_signals import LinuxSignals

# from core.models import UserExchange
# from django.contrib.auth.models import User
# import datetime
# import core.common.exch_lib as exch_lib
# import core.common.db_lib as db_lib
# from core.common import trade_logic
# from core.common import bybit
# from ccxt import BadSymbol
# from django.db import transaction
# from common_lib import security
# from django.common_lib import timezone

import logging
logger = logging.getLogger(__name__)


class Command(LinuxSignals, BaseCommand):
    help = 'Сканер текущих цен. Отслеживает заданные уровни и выдает сигналы для последующей рассылки пользователям. ' \
           'Сигнал выдается в redis-server в очередь settings.REDIS_QUEUE_PRICE_SCANNER в виде json-строки с атрибутами ' \
           'user, pair, signal_type, signal_string. '

    def __init__(self):
        super(Command, self).__init__()
        self.interval = 15
        # Предыдущие значения позиций, рассчитанные на прошлом шаге
        self.dct_saved_messages = {}
        # Кэш идентификаторов чатов телеграм для сделок
        self.dct_user_tgchat = {}

    def add_arguments(self, parser):
        parser.add_argument('-i', '--interval', type=int, help=u'Интервал опроса в секундах', default=15)

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return

        self.interval = options['interval']

        if self.interval < 5:
            logger.error("Установка интервала опроса менее 5 секунд нецелесообразна!")
            return

        msg = f"Запуск процесса контрля уровня цен price_scanner с интеравлом опроса {self.interval} сек."
        logger.info(msg)
        # self.setup_linux_signals()

        try:
            while True:
                begin = time.time()
                # Цикл по всем активным сделкам
                # logger.info("Анализ активных сделок")
                for deal in Deal.objects.filter(active=True):
                    # Сделка анализируется только в случае, если ее значение больше минимально значимого
                    if deal.sum_current >= settings.MIN_POSITION_VOLUME:
                        self.analyze_deal_price(deal)

                # Пауза на то кол-во секунд, которое нужно чтобы с предыдущего вызова прошло не менее self.interval сек.
                # При этом мониторим redis server, возможно придет команда на останоку работы
                stop_working = False
                while True:
                    redis_server.notify_watchdog(settings.REDIS_WATCHDOG_PRICE_SCANNER)
                    # Лезем в redis и проверяем, вдруг пришла команда на завершение работы системы в целом
                    if redis_server.is_system_state_running() is False or self.signal_exit is True:
                        logger.info(f"Получена команда на остановку")
                        stop_working = True
                        break
                    # Цикл на кол-во секунд в установленном интервале опроса,
                    # каждую секунду проверяем не нужно ли завершить поток и выйти
                    end = time.time()
                    passed = end - begin
                    if passed >= self.interval:
                        break
                    # Спим немножно
                    time.sleep(1)
                if stop_working is True:
                    break

            msg = f"Процесс контрля уровня цен price_scanner остановлен"
            logger.info(msg)
        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
        except BaseException as ex:
            msg = str(type(ex).__name__)
            if str(ex) != "":
                msg = msg + ":" + str(ex)
            logger.error(f"Процесс завершается: {msg} {errors.full_stack()}")
        return

    def analyze_deal_price(self, deal: Deal) -> None:
        """
        Анализ сделки на соответствие уровням контроля.
        Всю работа делается только, если для сделки заданы уровни контроля.
        :param deal:
        :return:
        """
        if len(deal.pnl_levels) > 0:
            pnl_levels = json.loads(deal.pnl_levels)
            if len(pnl_levels) > 0:
                # Сразу ищем telegram_id для пользователя, чтобы потом в цикле не искать
                try:
                    tgchat_id = self.dct_user_tgchat[deal.portfolio.user_id]
                except KeyError:
                    # Истории нет - сохраняем текущие значения в историю.
                    # Просто в текущем цикле не будет никаких изменений
                    result, tguser = TelegramUser.find_telegram_user_by_django_user_id(deal.portfolio.user_id)
                    if result is not None and result is True:
                        tgchat_id = tguser.chat_id if len(tguser.chat_id) > 0 else tguser.telegram_id
                    else:
                        tgchat_id = ""
                    self.dct_user_tgchat[deal.portfolio.user_id] = tgchat_id

                # Проверяем, было ли ранее отправлено сообщение по этой сделке
                try:
                    rmessage_prev = self.dct_saved_messages[deal.id]
                except KeyError:
                    rmessage_prev = None
                    # # Истории нет - сохраняем текущие значения в историю.
                    # # Просто в текущем цикле не будет никаких изменений
                    # self.dct_saved_messages[deal.id] = pnl_current
                    # pnl_prev = pnl_current

                # Создаем новое сообщение по текущим данным
                rmessage_new = Command.create_rmessage_price_change(deal, rmessage_prev, tgchat_id)
                if rmessage_prev is not None:
                    # Проходимся по уровням и сравниваем с ними текущее и предыдущее сообщение
                    for pnl_level in pnl_levels:
                        action = pnl_levels[pnl_level][settings.PNL_ACTION_KEY]
                        pnl_level = Decimal(pnl_level)
                        if action == settings.PNL_ACTION_SIGNAL:
                            low_boundary_prc = pnl_level - Decimal(settings.MIN_PROFIT_PRC)
                            high_boundary_prc = pnl_level + Decimal(settings.MIN_PROFIT_PRC)
                            if rmessage_new.pnl_prc > high_boundary_prc and rmessage_prev.pnl_prc < low_boundary_prc:
                                # Пересечение вверх. Отправляем сообщение
                                rmessage_new.is_increasing = True
                                self.send_message_to_redis(rmessage_new, pnl_level)
                            elif rmessage_new.pnl_prc < low_boundary_prc and rmessage_prev.pnl_prc > high_boundary_prc:
                                # Пересечение вниз. Отправляем сообщение
                                rmessage_new.is_increasing = False
                                self.send_message_to_redis(rmessage_new, pnl_level)
                else:
                    # Если предыдущего сообщения еще не было - просто сохраняем текущее
                    self.dct_saved_messages[rmessage_new.deal_id] = rmessage_new

    def send_message_to_redis(self, rmessage: RMessagePriceChange, pnl_level: Decimal) -> None:
        rmessage.is_zero_cross = True if pnl_level == 0 else False
        # Отправка сигнала о пересечении уровня доходности
        redis_server.push_msg_to_queue(settings.REDIS_QUEUE_PRICE_SCANNER, rmessage.get_json())
        self.dct_saved_messages[rmessage.deal_id] = rmessage

    @staticmethod
    def create_rmessage_price_change(deal: Deal, rmessage_prev: RMessagePriceChange, tgchat_id) -> RMessagePriceChange:
        rmessage = RMessagePriceChange()
        rmessage.is_increasing = True
        rmessage.user_id = deal.portfolio.user_id
        rmessage.deal_id = deal.id
        rmessage.symbol = deal.coin_pair.symbol
        rmessage.pnl_prc = deal.pnl_current.pnl_prc
        rmessage.pnl_val = deal.pnl_current.pnl_val
        rmessage.tg_chat_id = tgchat_id
        if rmessage_prev is not None:
            rmessage.is_increasing = True if rmessage.pnl_prc > rmessage_prev.pnl_prc else False
        else:
            rmessage.is_increasing = False
        return rmessage
