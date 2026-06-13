from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['data_loader']
from logging import config
config.dictConfig(settings.LOGGING)

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import UserExchange
from core.common import data_loader as dl
from common_lib import errors

# import time
# import datetime
# from common_lib import security
# from core.redis import redis_global as redis_server
# from core.models import CoinPair

import logging
logger = logging.getLogger(__name__)

# from django.common_lib import timezone
# from django.conf import settings
# from django.contrib.auth.models import User
# from core.models import UserExchange
# from core.models import Trade
# from django.db import transaction
# import core.common.exch_lib as exch_lib


class Command(BaseCommand):
    help = 'Загрузка исторических данных по сделкам. '

    def __init__(self):
        super().__init__()
        self.file_name = ''
        self.file_format = ''
        self.csv_delimeter = ';'
        self.exch_name = ''
        self.user_name = ''
        self.etc_shift = 0

    def add_arguments(self, parser):
        parser.add_argument('-f', '--file_name', type=str, help='Путь к файлу для загрузки')
        parser.add_argument('-r', '--file_format', type=str, help='Формат файла (general=>csv, bybit=>xls)')
        parser.add_argument('-c', '--csv_delimeter', type=str, help='Разделитель столбцов для файла в формате csv')
        parser.add_argument('-e', '--exch_name', type=str, help='Наименование биржи, откуда данные')
        parser.add_argument('-u', '--user_name', type=str, help='Имя пользователя - владельца данных')
        parser.add_argument('-t', '--etc_shift', type=str, help='Смещение (в часах), на которое нужно сдвинуть время чтобы получить время ETC', default=0)

    def handle(self, *args, **options):
        self.file_name = options['file_name']
        self.file_format = options['file_format']
        self.csv_delimeter = options['csv_delimeter']
        self.exch_name = options['exch_name']
        self.user_name = options['user_name']
        self.etc_shift = options['etc_shift']

        if self.file_name is None or len(self.file_name) == 0:
            logger.error('Не задано имя файла')
            return
        if self.file_format is None or len(self.file_format) == 0:
            logger.error('Не задан формат файла (general, bybit)')
            return
        if self.csv_delimeter is None or len(self.csv_delimeter) == 0:
            logger.error('Не задан разделитель столбцов в файле csv')
            return
        if self.exch_name is None or len(self.exch_name) == 0 or self.exch_name not in settings.SUPPORTED_EXCHANGES:
            logger.error('Не корректно задано имя биржи')
            return
        if self.user_name is None or len(self.user_name) == 0:
            logger.error('Не задано имя пользователя')
            return

        msg = f"Загрузка файла {self.file_name} с данными биржи {self.exch_name} для пользователя {self.user_name} в формате {self.file_format}"
        logger.info(msg)

        try:
            dj_user = User.objects.get(username=self.user_name)
            if dj_user is None:
                logger.error(f"Пользователь по имени: {self.user_name} не найден")
                return
        except Exception as ex:
            logger.error(f"Ошибка получения пользователя по имени: {ex}")
            return

        try:
            ret, exch_or_msg = UserExchange.find_exchange_for_user(dj_user.id, self.exch_name)
            if ret is None or ret is False:
                logger.error(exch_or_msg)
                return
            else:
                user_exchange = exch_or_msg

            self.file_format = self.file_format.upper()
            if self.file_format == 'GENERAL':
                dl.load_deals_general(self.file_name, user_exchange, self.csv_delimeter, self.etc_shift)
            elif self.file_format == 'BYBIT':
                dl.load_deals_bybit(self.file_name, user_exchange)
            logger.info("Загрузка завершена")
        except Exception as ex:
            logger.error(f"Ошибка обработки файла: {ex} {errors.full_stack()}")
