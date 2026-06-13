from django.db.models import ObjectDoesNotExist
from tgbot.models import TelegramUser
from core.models import Deal
from core.models import UserExchange
# from django.contrib.auth.models import User
from locales.ids import Words
from dateutil import parser
from datetime import datetime, timezone, timedelta

import logging
logger = logging.getLogger(__name__)


 # ======================================================================
# Поиск зарегистрированного пользователя по его имени в системе
# ======================================================================
def get_open_positions_count(telegram_user_id: str) -> int:
    u = TelegramUser.objects.get(telegram_id=telegram_user_id)
    return Deal.objects.filter(portfolio__user_id=u.user_id, active=True).count()


def get_user_exchanges_count(telegram_user_id: str) -> int:
    u = TelegramUser.objects.get(telegram_id=telegram_user_id)
    return UserExchange.objects.filter(user_id=u.user_id, active=True).count()

def extract_dates(interval: str, date_1, date_2) -> (datetime, datetime):
    if interval == Words.DATES.name:
        # За конкретные даты: нужно преобразовать строки в datetime
        if type(date_1) == str:
            if len(date_1) == 0:
                raise Exception(f"Передана некорректныая дата начала={date_1}")
            else:
                d_begin = parser.parse(date_1).replace(tzinfo=timezone.utc)
        else:
            d_begin = date_1
        if type(date_2) == str:
            if len(date_2) == 0:
                raise Exception(f"Передана некорректныая дата окончания={date_2}")
            else:
                d_end = parser.parse(date_2).replace(tzinfo=timezone.utc)
        else:
            d_end = date_2
    else:
        dt_now = datetime.now()
        dt_now = datetime(dt_now.year, dt_now.month, dt_now.day, 0, 0, 0, tzinfo=timezone.utc)
        d_end = datetime(dt_now.year, dt_now.month, dt_now.day, 23, 59, 59, tzinfo=timezone.utc)
        if interval == Words.DAY.name:
            d_begin = dt_now
        elif interval == Words.WEEK.name:
            # Понедельник
            d_begin = dt_now - timedelta(dt_now.weekday())
        elif interval == Words.MONTH.name:
            # Первый день месяца
            d_begin = datetime(dt_now.year,  dt_now.month, 1, 0, 0, 0)
        elif interval == Words.YEAR.name:
            # Первый день года
            d_begin = datetime(dt_now.year,  1, 1, 0, 0, 0)
        elif interval == Words.TOTAL.name:
            # За весь период, т.е. дату начала ставим на самый минимум и не будем потом учитывать в фильтрах
            d_begin = datetime.min
        else:
            raise Exception(f"Задан некорректный период: {interval}")
    return d_begin, d_end
