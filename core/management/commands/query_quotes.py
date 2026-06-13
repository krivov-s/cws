import requests

from django.conf import settings

import json
import time
from django.core.management.base import BaseCommand
from core.redis import redis_global as redis_server
from core.redis.redis_global import set_quote as redis_set_quote
from decimal import *
from common_lib import errors
from core.common.linux_signals import LinuxSignals
from core.models import Deal

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['query_quotes']

from logging import config
config.dictConfig(settings.LOGGING)

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import UserExchange
from core.common import data_loader as dl
from common_lib import errors

import logging
logger = logging.getLogger(__name__)

class Command(LinuxSignals, BaseCommand):
    help = 'Загрузка получение текущих котировок от coinmarketcap '

    def __init__(self):
        super().__init__()
        self.interval = 1

    def add_arguments(self, parser):
        parser.add_argument('-i', '--interval', type=int, help=u'Интервал опроса в минутах', default=5)

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return

        self.interval = options['interval']

        if self.interval < 5:
            logger.error("Установка интервала опроса менее 5 минут не разрешена!")
            return

        msg = f"Запуск процесса получения котировок с интеравлом опроса {self.interval} мин."
        logger.info(msg)

        try:
            api_key = settings.COIN_MARKET_CAP_API_KEY
            endpoint_url = settings.COIN_MARKET_CAP_API_ENDPOINT

            if api_key == "":
                logger.error(f"в settings не установлен ключ COIN_MARKET_CAP_API_KEY")
                return

            if endpoint_url == "":
                logger.error(f"в settings не установлен адрес COIN_MARKET_CAP_API_ENDPOINT")
                return

            while True:
                begin = time.time()

                fetch_and_store_quotes(api_key, endpoint_url)

                # Пауза на то кол-во минут, которое нужно чтобы с предыдущего вызова прошло не менее self.interval мин.
                # При этом мониторим redis server, возможно придет команда на останоку работы
                stop_working = False
                while True:
                    redis_server.notify_watchdog(settings.REDIS_WATCHDOG_QUERY_QUOTES)
                    # Лезем в redis и проверяем, вдруг пришла команда на завершение работы системы в целом
                    if redis_server.is_system_state_running() is False or self.signal_exit is True:
                        logger.info(f"Получена команда на остановку")
                        stop_working = True
                        break
                    # Цикл на кол-во секунд в установленном интервале опроса,
                    # каждую секунду проверяем не нужно ли завершить поток и выйти
                    end = time.time()
                    passed = end - begin
                    if passed >= self.interval*60:
                        break
                    # Спим немножно
                    time.sleep(2)
                if stop_working is True:
                    break

            msg = f"Процесс чтения котировок query_quotes остановлен"
            logger.info(msg)
        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
        except BaseException as ex:
            msg = str(type(ex).__name__)
            if str(ex) != "":
                msg = msg + ":" + str(ex)
            logger.error(f"Процесс завершается: {msg} {errors.full_stack()}")
        return


def fetch_and_store_quotes(api_key, endpoint_url):
    """
    Получает котировки с CoinMarketCap и сохраняет их в Redis.

    :param api_key: API ключ от CoinMarketCap
    :param endpoint_url: Адрес для подключения к CoinMarketCap
    """

    symbols = build_symbols_list()
    if len(symbols) == 0:
        return

    headers = {
        'Accepts': 'application/json',
        'X-CMC_PRO_API_KEY': api_key,
    }

    params = {
        'symbol': ','.join(symbols),
    }

    try:
        response = requests.get(endpoint_url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()

        quotes = data.get('data', {})
        for symbol in symbols:
            quote_data = quotes.get(symbol)
            if quote_data:
                # v2 API возвращает список данных, берём первый элемент
                pair = symbol + 'USDT'
                quote = quote_data[0]['quote']['USD']['price']
                redis_set_quote(pair, quote)
            else:
                logger.info(f"Нет данных для токена: {symbol}")
        logger.info(f"Цикл получения и сохранения в redis котировок успешно завершен")

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при обращении к CoinMarketCap API: {e}")

def build_symbols_list():
    symbols_list = []
    for deal in Deal.objects.filter(active=True):
        # Сделка анализируется только в случае, если она активна (не закрыта)
        if deal.active:
            symbols_list.append(deal.coin_pair.coin_base.ticker)
    return symbols_list
