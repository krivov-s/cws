"""
=================================================================================================================
Выполненно как синхронный модуль.
При увеличении нагрузки необходимо будет рассмотреть возможность рефакторинга в асинхронный режим
Узким местом будет доступ к данным через объектную модель django.
При появлении асинхронного django (модуля доступа к БД) - 100% нужно будет переделывать.
=================================================================================================================
"""
from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['redis_worker']
from logging import config
config.dictConfig(settings.LOGGING)

from tgbot.models import TelegramUser
from django.core.management.base import BaseCommand
from core.redis import redis_global as redis_server
from core.redis.redis_helpers import RMessageTrade
from core.redis.redis_helpers import RMessagePriceChange
from core.redis.redis_message_telegram import RMessageTelegram
from core.redis.redis_helpers import RMessageQueryPosition
from core.redis.redis_helpers import RMessageQueryPNL
from core.redis.redis_helpers import RMessageQueryReport
from core.reports import simple as reports_simple
from core.reports import excel as reports_excel
from common_lib import errors, helpers
# import core.common.constants as constants
from datetime import date, datetime, timedelta, timezone
from dateutil import parser
from core.common.linux_signals import LinuxSignals
from locales.ids import Words

# from zoneinfo import ZoneInfo
# import json
# from tgbot.bot_global import bot as telegram_bot
# from asgiref.sync import async_to_sync
# import sys
# from tgbot.bot_global import bot
# from django.common_lib import timezone

import logging
logger = logging.getLogger(__name__)


class Command(LinuxSignals, BaseCommand):
    help = 'Обработчик очереди из redis (tg_queries)'

    # def add_arguments(self, parser):
    #     parser.add_argument('interval', type=int, help=u'Интервал опроса в секундах')
    #     parser.add_argument('exchange', type=str, help=u'Наименование биржи')
    #     # необязательный аргумент
    #     parser.add_argument('-g', '--group', type=str, help=u'Наименование группы клиентов для опроса')

    # def __init__(self):
    #     super().__init__()

    def handle(self, *args, **kwargs):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return
        else:
            logger.info(f"Запуск обработчика запросов из Redis.")

        try:
            keys_list = [
                settings.REDIS_QUEUE_ASK_POSITIONS,
                settings.REDIS_NEW_TRADE_ARRIVED,
                settings.REDIS_QUEUE_PRICE_SCANNER,
                settings.REDIS_QUEUE_ASK_PNL,
                settings.REDIS_QUEUE_ASK_REPORT
            ]
            while True:
                redis_server.notify_watchdog(settings.REDIS_WATCHDOG_REDIS_WORKER)
                # Ждем нового сообщения в очереди, если не поступило - через секунду выходим по таймауту
                message = redis_server.server.brpop(keys_list, 1)
                if message is not None:
                    str_queue_name = message[0].decode()
                    byte_message_body = message[1]
                    # message_json = json.loads(byte_message_body)
                    if str_queue_name == settings.REDIS_NEW_TRADE_ARRIVED:
                        # В системе зарегистрирован новый трейд - отправляем сообщение
                        Command.process_new_trade(byte_message_body)
                    elif str_queue_name == settings.REDIS_QUEUE_ASK_POSITIONS:
                        # От пользователя телеграмм поступил запрос на позицию по конкретной монете
                        Command.process_user_position_request(byte_message_body)
                        # msg = f"Обработка сообщения из очереди {str_queue_name} от пользователя {message_json['tg_user_id']}"
                        # logger.info(msg)
                        # bot.sendMessage(int(message_body['tg_chat_id']), msg)
                    elif str_queue_name == settings.REDIS_QUEUE_PRICE_SCANNER:
                        # поступил информация от подсистемы анализа цен для пользователя
                        Command.send_price_scanner_message(byte_message_body)
                    elif str_queue_name == settings.REDIS_QUEUE_ASK_PNL:
                        # От пользователя телеграмм поступил запрос на расчет PnL
                        Command.process_user_pnl_request(byte_message_body)
                    elif str_queue_name == settings.REDIS_QUEUE_ASK_REPORT:
                        # От пользователя телеграмм поступил запрос на подготовку отчета
                        Command.process_user_report_request(byte_message_body)

                if redis_server.is_system_state_running() is False or self.signal_exit is True:
                    logger.info(f"Получена команда на остановку")
                    break

        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
        except Exception as ex:
            logger.error(ex)

        logger.info(f"Работа обработчика зпросов из Redis остановлена.")

    @staticmethod
    def process_new_trade(byte_message_body: bytes) -> None:
        """
        Метод обрабатывает сообщение из очереди поступления новых сделок REDIS_NEW_TRADE_ARRIVED.
        Результат обработки запроса отправляется в очередь REDIS_QUEUE_SEND_MSG_TO_TG для отправки в телеграм
        :param byte_message_body: сериализованный в json объект RMessageTrade
        :return:
        """
        try:
            redis_trade = RMessageTrade()
            redis_trade.load_from_json(byte_message_body)
            ret, tg_user = TelegramUser.find_telegram_user_by_django_user_name(redis_trade.user_name)
            if ret is True:
                msg = RMessageTelegram()
                msg.tg_chat_id = tg_user.chat_id
                msg.message = redis_trade.info_message
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
            else:
                logger.info(f"REDIS WORKER: {redis_trade}")
        except Exception as ex:
            logger.error(f"Возникло исключение при обработке события новой сделки из Redis: {ex}")

    @staticmethod
    def send_price_scanner_message(byte_message_body: bytes) -> None:
        """
        Метод обрабатывает сообщение из очереди сканера текущих цен REDIS_QUEUE_PRICE_SCANNER.
        Результат обработки запроса отправляется в очередь REDIS_QUEUE_SEND_MSG_TO_TG для отправки в телеграм
        :param byte_message_body: сериализованный в json объект RMessagePriceChange
        :return:
        """
        try:
            redis_price_change = RMessagePriceChange()
            redis_price_change.load_from_json(byte_message_body)
            msg = RMessageTelegram()
            msg.tg_chat_id = redis_price_change.tg_chat_id
            msg.message = redis_price_change.info_message
            redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
        except Exception as ex:
            logger.error(f"Возникло исключение при обработке сообщения от price_scanner: {ex}")
        # msg = f"Обработка сообщения из подсистемы price_scanner для пользователя" # {message_body['tg_user_id']}
        # # bot.sendMessage(int(message_body['tg_chat_id']), msg)
        # logger.info(msg)

    @staticmethod
    def process_user_position_request(byte_message_body: bytes) -> None:
        """
        Запрос информации по текущим открытым позициям пользователя.
        Формат запроса: {'symbol': pair, 'tg_user_id': user_id, 'tg_chat_id': chat_id}
        Результат обработки запроса отправляется в очередь REDIS_QUEUE_SEND_MSG_TO_TG для отправки в телеграм
        :param byte_message_body: запрос, полученный от сервера redis
        :return:
        """
        msg_query = RMessageQueryPosition()
        try:
            # request = {'symbol': pair, 'tg_user_id': user_id, 'tg_chat_id': chat_id}
            msg_query.load_from_json(byte_message_body)
            if msg_query.action == RMessageQueryPosition.ACTION_QUERY:
                # Получаем информацию по позициям пользователя
                if msg_query.symbol == Words.ALL_POSITIONS.name:
                    mini_reports = reports_simple.get_all_open_positions(msg_query.tg_user_id)
                else:
                    mini_reports = reports_simple.get_pair_open_positions(msg_query.symbol, msg_query.tg_user_id)
                for mini_report in mini_reports:
                    msg_report = RMessageTelegram()
                    msg_report.tg_chat_id = msg_query.tg_chat_id
                    msg_report.message = mini_report
                    # Каждый отчет отправляем отдельным сообщением
                    redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg_report.get_json())
            else:
                msg_report = RMessageTelegram()
                msg_report.tg_chat_id = msg_query.tg_chat_id
                msg_report.message = f"Передан неизвестный тип запроса: {msg_query.action}"
                logger.error(msg_report.message)
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg_report.get_json())
            # elif msg_query.action == RMessageQueryPosition.ACTION_DELETE:
            #     # Запрос на удаление позиции
            #     pass
        except Exception as ex:
            if msg_query.tg_chat_id != "":
                err = f"Возникло исключение при обработке запроса позиции пользователя: {ex}"
                msg_report = RMessageTelegram()
                msg_report.tg_chat_id = msg_query.tg_chat_id
                if settings.DEBUG is True:
                    msg_report.message = err
                else:
                    msg_report.message = errors.ask_admin
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg_report.get_json())
            logger.error(ex, exc_info=True)

    @staticmethod
    def process_user_pnl_request(byte_message_body: bytes) -> None:
        """
        Запрос на расчет PnL от пользователя. Интервалы определены в Words.
        Результат обработки запроса отправляется в очередь REDIS_QUEUE_SEND_MSG_TO_TG для отправки в телеграм
        :param byte_message_body: запрос, полученный от сервера redis
        :return:
        """
        try:
            msg_query = RMessageQueryPNL()
            msg_query.load_from_json(byte_message_body)
            # if len(msg_query.coin_id) == 0:
            #     logger.error("Не задана монета для получения PnL")
            if len(msg_query.interval) == 0:
                logger.error("Не задан временной интервал получения PnL")
            # Получаем информацию по позициям пользователя
            date_1, date_2 = helpers.extract_dates(msg_query.interval, msg_query.date_1, msg_query.date_2)
            try:
                tg_user = TelegramUser.objects.get(telegram_id=msg_query.tg_user_id)
            except TelegramUser.DoesNotExist:
                err = f"Пользователь с telegram_id = {msg_query.tg_user_id} не зарегистрирован в системе"
                logger.error(err)
                msg = RMessageTelegram()
                msg.tg_chat_id = msg_query.tg_chat_id
                msg.message = err
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
                return
            mini_report = reports_simple.get_pnl_coin(msg_query.portfolio_id,
                                                      msg_query.coin_id,
                                                      date_1, date_2,
                                                      tg_user.user_id)
            msg = RMessageTelegram()
            msg.tg_chat_id = msg_query.tg_chat_id
            msg.message = mini_report
            redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
        except Exception as ex:
            logger.error(f"Возникло исключение при обработке запроса PnL пользователя: {ex}", exc_info=True)   # \n{errors.full_stack()}

    @staticmethod
    def process_user_report_request(byte_message_body: bytes) -> None:
        """
        Запрос на подготовку отчета от пользователя
        Результат обработки запроса отправляется в очередь REDIS_QUEUE_SEND_MSG_TO_TG для отправки в телеграм
        :param byte_message_body: запрос, полученный от пользователя через сервер redis
        :return:
        """
        msg_query = RMessageQueryReport()
        try:
            msg_query.load_from_json(byte_message_body)
            msg = RMessageTelegram()
            msg.tg_chat_id = msg_query.tg_chat_id
            if len(msg_query.report_name) == 0:
                msg.message = "Не задано наименование отчета"
                logger.error(msg.message)
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
                return
            try:
                tg_user = TelegramUser.objects.get(telegram_id=msg_query.tg_user_id)
            except TelegramUser.DoesNotExist:
                err = f"Пользователь с telegram_id = {msg_query.tg_user_id} не зарегистрирован в системе"
                logger.error(err)
                msg.message = err
                redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
                return
            if msg_query.report_name == Words.PORTFOLIO.name:
                report_path = reports_excel.portfolio(tg_user.user_id)
                if report_path == "":
                    msg.message = "Данные для отчета отсутствуют"
                else:
                    msg.message = "Отчет подготовлен"
                    msg.file_path = report_path
                    msg.file_name = "portfolio.xlsx"
            elif msg_query.report_name == Words.REPORT_DEPO.name:
                msg.message = reports_simple.get_all_wallets(tg_user.user_id)
            elif msg_query.report_name == Words.REPORT_DEALS.name:
                if len(msg_query.coin) == 0:
                    msg.message = "Не задана монета для построения отчета"
                    logger.error(msg.message)
                elif len(msg_query.interval) == 0:
                    msg.message = "Не задан временной интервал для построения отчета"
                    logger.error(msg.message)
                else:
                    coin = "" if msg_query.coin == Words.ALL_COINS.name else msg_query.coin
                    date_1, date_2 = helpers.extract_dates(msg_query.interval, msg_query.date_1, msg_query.date_2)
                    report_path = reports_excel.trades(tg_user.user_id, coin, date_1, date_2)
                    if report_path == "":
                        msg.message = "Данные для отчета отсутствуют"
                    else:
                        msg.message = "Отчет подготовлен"
                        msg.file_path = report_path
                        msg.file_name = "trades.xlsx"
            # отправка в Телеграмм подготовленного сообщения
            redis_server.push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg.get_json())
        except Exception as ex:
            logger.error(f"Возникло исключение при обработке пользователя на подготовку отчета {msg_query.report_name}", exc_info=True)  # : {ex}\n{errors.full_stack()}


'''
def answer_coin_open_positions(coin, message):
    logger.info(f"Получен запрос на открытую позицию по монете {coin}. chat_id = {message.chat.id}. username = {message.chat.username}.")
    conn = db_lib.get_connection()
    deals = helpers.read_coin_deals_from_db(coin, conn)
    if (deals is None or len(deals) == 0):
        bot_send_message(message.chat.id, text=f"*Открытые позиции по {coin} отсутствуют*")
    else:
        for deal in deals:
            deal_params = db_lib.get_deal_params(deal[0], conn)
            exch_name = deal[4]
            if (params.exchange_keys[exch_name]['is_active'] == False):
                logger.info(f"Работа с биржей {exch_name} временно заблокирована.")
            else:
                str_positions = bot_msg_builder.build_open_positions(coin, exch_name, deal_params)
                bot_send_message(message.chat.id, text=f"*=======OPEN-POSITION========*\n {str_positions} *=======OPEN-POSITION========*\n", parse_mode="Markdown")
'''