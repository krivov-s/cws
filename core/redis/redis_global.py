import datetime
from decimal import *
from django.conf import settings
from django.contrib.auth.models import User
import redis

from core.redis.redis_message_telegram import RMessageTelegram
from tgbot.models import TelegramUser
# import json
# from enum import Enum
# from email._parseaddr import quote

import logging
logger = logging.getLogger(__name__)

# class SystemStateValues(Enum):
#     KEY = 'system_state'
#     RUN = 'running'
#     STOP = 'stopped'
#
#     @staticmethod
#     def string2value(strval:str):
#         strval = strval.lower()
#         if strval == 'running':
#             return SystemStateValues.RUN
#         if strval == 'stopped':
#             return SystemStateValues.STOP
#         return None
#

try:
    pool = redis.ConnectionPool(host=settings.REDIS_HOST,
                                port=settings.REDIS_PORT,
                                db=settings.REDIS_DB_NUM,
                                username=settings.REDIS_USER,
                                password=settings.REDIS_PASSWORD)
    server = redis.StrictRedis(connection_pool=pool) #, charset="utf-8", decode_responses=True
    server.ping()
    logger.debug(f"Connected to redis server at {settings.REDIS_HOST}:{settings.REDIS_PORT}")
except Exception as e:
    logger.error(e)
    exit(1)


def notify_watchdog(watchdog_name: str):
    stime = datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    server.set(name=watchdog_name, value=stime)


def get_watchdog(watchdog_name: str) -> datetime.datetime | None:
    stime = datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    value = server.get(name=watchdog_name)
    if value is not None:
        value =  value.decode()
        dt = datetime.datetime.strptime(value, "%d.%m.%Y %H:%M:%S")
        return dt
    else:
        return None


def set_quote(pair:str, quote:float) -> None:
    """
    Запись в redis_server котировки торговой пары
    :param pair: торговая пара
    :param quote: котировка
    :return:
    """
    server.set(name=pair, value=str(quote))
    # logger.debug(f"redis: set {pair} = {quote}")


def get_quote(pair:str) -> Decimal:
    """
    Чтение из redis_server котировки торговой пары
    :param pair: торговая пара
    :return: котировка
    """
    value = server.get(pair)
    if value is not None:
        try:
            return Decimal(value.decode())
        except:
            return Decimal(0)
    else:
        return Decimal(0)


def is_system_state_running() -> bool:
    """
    Возвращает True если для всей системы в целом, всех сервисов, дана команда на остановку
    В противном случае - False
    """
    value = server.get(settings.REDIS_SYS_STATE_KEY)
    if value is not None:
        if value.decode() == settings.REDIS_SYS_STATE_VALUE_STOP:
            return False
        else:
            return True
    else:
        return False


def get_system_state_string() -> str:
    if is_system_state_running() is True:
        ret = f"Система функционирует: в redis server установлен флаг " \
              f"{settings.REDIS_SYS_STATE_KEY}:{settings.REDIS_SYS_STATE_VALUE_RUN}"
    else:
        ret = f"Система не запущена: в redis server установлен флаг " \
              f"{settings.REDIS_SYS_STATE_KEY}:{settings.REDIS_SYS_STATE_VALUE_STOP}"
    return ret


def set_system_state_stop():
    """
    Устанавливает флаг для всей системы в целом, всех сервисах, о необходимости завершить работу
    """
    server.set(name=settings.REDIS_SYS_STATE_KEY, value=settings.REDIS_SYS_STATE_VALUE_STOP)


def set_system_state_run():
    """
    Устанавливает флаг для всей системы в целом, всех сервисах, о возможности продолжать работу
    """
    server.set(name=settings.REDIS_SYS_STATE_KEY, value=settings.REDIS_SYS_STATE_VALUE_RUN)


def set_new_pair_flag(flag_value: bool):
    """
    Устанавливает флаг того, что в системе появилась новая торговая пара.
    Это сигнал для подсистемы stream_quotes о том, что нужно перезапуститься с новым списком
    """
    flag_value = "1" if flag_value is True else "0"
    server.set(name=settings.REDIS_NEW_PAIR_ARRIVED, value=flag_value)


def get_new_pair_flag() -> bool:
    """
    Возвращает признак того, установлен флаг появления новой торговой пары или нет
    :return: True - в системе новая пара, False - изменений нет
    """
    value = server.get(settings.REDIS_NEW_PAIR_ARRIVED)
    if value is not None:
        v = value.decode().upper()
        if v == "1":
            return True
        else:
            return False
    else:
        return False


def push_msg_to_queue(queue_name: str, message_text: str) -> None:
    server.lpush(queue_name, message_text)


def push_msg_to_telegram_queue(msg: str, chat_id: str = "", user: int | User = None):
    """
    Формирование и постановка в очередь сообщения для отправки в Телеграмм
    :param msg: Текст сообщения
    :param chat_id: Чат, в который отправлять. Если не указать - нужно передать пользователя.
    :param user: id пользователя и объект. По пользователю будет найден его chat_id с ботом
    :return:
    """
    if len(msg) == 0:
        raise Exception("Нельзя передавать пустое сообщение!")

    if chat_id == "":
        if type(user) is int:
            user = User.objects.get(id=user)

        tguser: TelegramUser = TelegramUser.objects.filter(user_id=user.id).first()
        if tguser is None:
            raise Exception(f"Пользователь {user.username} не зарегистрировался в системе как Telegram-user")
        chat_id = tguser.chat_id
        if chat_id == "":
            raise Exception(f"У пользователя {user.username} не установлен chat_id с сервером")

    msg_report = RMessageTelegram()
    msg_report.tg_chat_id = chat_id
    msg_report.message = msg
    # Каждый отчет отправляем отдельным сообщением
    push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg_report.get_json())


def push_msg_to_admin_tg(msg: str):
    """
    Отправка сообщение администратору в его телеграмм. ID чата определен в settings.BOT_ADMIN_CHAT_ID
    :param msg: Текст сообщения
    """
    msg_report = RMessageTelegram()
    msg_report.tg_chat_id = settings.BOT_ADMIN_CHAT_ID
    msg_report.message = msg
    push_msg_to_queue(settings.REDIS_QUEUE_SEND_MSG_TO_TG, msg_report.get_json())

# def pop_new_trade() -> str:
#     tuple_trade = server.brpop(settings.REDIS_NEW_TRADE_ARRIVED)
#     if tuple_trade is not None and len(tuple_trade) > 0:
#         return tuple_trade[1]
#     else:
#         return ""

