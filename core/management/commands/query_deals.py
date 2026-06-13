from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['query_deals']
from logging import config
config.dictConfig(settings.LOGGING)

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import UserExchange
import time
import datetime
import core.common.exch_lib as exch_lib
import core.common.db_lib as db_lib
from core.redis import redis_global as redis_server
from core.redis.redis_helpers import RMessageTrade
from core.redis.redis_message_telegram import RMessageTelegram
from core.common import trade_logic
from core.common import bybit
from core.models import Deal
from core.models import Trade
from ccxt import BadSymbol
from core.common.linux_signals import LinuxSignals
from common_lib import errors
# from django.db import transaction
# from common_lib import security
# from django.common_lib import timezone

import logging
logger = logging.getLogger(__name__)


class Command(LinuxSignals, BaseCommand):
    help = 'Опрос бирж через ccxt - все монеты сразу'

    def __init__(self):
        super(Command, self).__init__()
        self.interval = 15
        self.exchange = ''
        self.group_name = ''
        # self.user = 'ccxt_worker'
        # self.passwd = 'pass'
        # self.current_user = None

    def add_arguments(self, parser):
        parser.add_argument('-i', '--interval', type=int, help=u'Интервал опроса в секундах', default=15)
        # parser.add_argument('-u', '--user', type=str, help=u'Сохранение данных от имени django user')
        # parser.add_argument('-p', '--passwd', type=str, help=u'Пароль django user')
        # parser.add_argument('-e', '--exchange', type=str, help=u'Наименование биржи', default='bybit')
        # необязательный аргумент
        parser.add_argument('-g',
                            '--group',
                            type=str,
                            help=u'Наименование группы клиентов для опроса. '
                                 u'Если не задано - все зарегистрированные пользователи',
                            default='')

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return

        self.interval = options['interval']
        # self.exchange = options['exchange']
        self.group_name = options['group']
        # time = timezone.now().strftime('%X')
        # self.user = options['user']
        # self.passwd = options['passwd']

        if self.interval < 5:
            logger.error("Установка интервала опроса менее 5 секунд нецелесообразна!")
            return

        # if self.user == '' or self.passwd == '':
        #     logger.error("Обязательно должны быть заданы имя пользователя и пароль")
        #     return

        # res_val, msg_or_user = security.check_create_user(name=self.user,
        #                                                   password=self.passwd,
        #                                                   telegram_id=0,
        #                                                   chat_id=0,
        #                                                   force_create=True)
        # if res_val is False:
        #     logger.error(f"Не удалось зарегистрироваться с заданными user/password: {msg_or_user}")
        #     return
        # else:
        #     self.current_user = msg_or_user

        if self.group_name != '':
            msg = f"Запуск процесса опроса бирж с интервалом опроса {self.interval} сек. Группа клиентов: {self.group_name}"
        else:
            msg = f"Запуск процесса опроса бирж с интервалом опроса {self.interval} сек. Цикл по всем клиентам"
        logger.info(msg)
        # self.setup_linux_signals()

        try:
            while True:
                if self.group_name != '':
                    msg = f"Итерация по группе клиентов пока не релаизована. Запуск цикла по всем клиентам."
                    logger.info(msg)
                begin = time.time()
                # Цикл по пользователям
                for user in User.objects.all():
                    # Цикл по биржам, зарегистрированным для данного пользователя
                    for exchange in UserExchange.objects.filter(user=user, is_active=True):
                        if settings.SUPPORTED_EXCHANGES[exchange.name]['lib'] in ('ccxt', 'huobi'):
                            Command.process_ccxt(exchange)
                        elif settings.SUPPORTED_EXCHANGES[exchange.name]['lib'] == 'pybit':
                            Command.process_pybit(exchange)
                        elif settings.SUPPORTED_EXCHANGES[exchange.name]['lib'] == 'ccxt_binance':
                            Command.process_binance(exchange)
                        else:
                            logger.warning(f"Опрос биржи {exchange.name} еще не реализован!")

                # Пауза на то кол-во секунд, которое нужно чтобы с предыдущего вызова прошло не менее self.interval сек.
                # При этом мониторим redis server, возможно придет команда на останоку работы
                stop_working = False
                while True:
                    redis_server.notify_watchdog(settings.REDIS_WATCHDOG_QUERY_DEALS)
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
                    # Спим 5 секунд
                    time.sleep(1)
                if stop_working is True:
                    break

            msg = f"Процесс опроса бирж остановлен."
            logger.info(msg)
        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
        except Exception as ex:
            msg = str(type(ex).__name__)
            if str(ex) != "":
                msg = msg + ":" + str(ex)
            logger.error(f"Процесс завершается: {msg}", exc_info=True)

    @staticmethod
    def process_ccxt(exchange: UserExchange) -> None:
        """
        Опрос биржи (запрос сделок) с использованием ccxt с ключами данного пользователя
        :param exchange: объект биржи пользователя
        :return: None
        """
        try:
            logger.debug(f"{exchange.user.username}.{exchange.name} processing")
            now_time = datetime.datetime.now(datetime.timezone.utc)
            if exchange.last_sync_time is None:
                # Если это первая синхронизация - отматываем на месяц назад
                exchange.last_sync_time = now_time - datetime.timedelta(days=30)
            t_since = int(exchange.last_sync_time.timestamp()) * 1000
            exch_ccxt = exch_lib.get_ccxt_exchange(exchange)
            ccxt_trades = exch_ccxt.fetch_my_trades(since=t_since)
            # Сохраняем полученный массив в БД поштучно
            if len(ccxt_trades) > 0:
                ccxt_trades = trade_logic.sort_trades_dictionary(trades=ccxt_trades, sort_field='datetime')
                for ccxt_trade in ccxt_trades:
                    trade, arr_objects = trade_logic.load_from_trade_ccxt_spot(exchange, ccxt_trade)
                    if trade is not None:
                        trade_logic.save_trade(arr_objects)
                        logger.info(f"Получен с биржи {trade}")
                        Command.push_new_trade(trade)

            exchange.last_sync_time = now_time  # .astimezone(datetime.timezone.utc)
            # todo: проверить а произойдет ли запись, учитывая что открыт цикл по биржам?
            exchange.save()
            logger.debug(f"{exchange.user.username}.{exchange.name} completed")
        except Exception as ex:
            msg = f"{exchange} => ошибка при получении сделок с биржи => {ex}"
            logger.error(msg, exc_info=True)

    @staticmethod
    def process_pybit(exchange: UserExchange) -> None:
        """
        Опрос биржи (запрос сделок) с использованием pybit с ключами данного пользователя
        :param exchange: объект биржи пользователя
        :return: None
        """
        try:
            logger.debug(f"{exchange.user.username}.{exchange.name} processing")
            now_time = datetime.datetime.now(datetime.timezone.utc)
            if exchange.last_sync_time is None:
                # Если это первая синхронизация - отматываем на месяц назад
                exchange.last_sync_time = now_time - datetime.timedelta(days=30)
            # t_since = int(exchange.last_sync_time.timestamp()) * 1000
            bybit_trades = bybit.load_spot_trades(exchange)
            # Сохраняем полученный массив в БД поштучно
            if len(bybit_trades) > 0:
                bybit_trades = trade_logic.sort_trades_dictionary(trades=bybit_trades, sort_field='executionTime')
                for bybit_trade in bybit_trades:
                    trade, arr_objects = trade_logic.load_from_trade_bybit_spot(exchange, bybit_trade, True)
                    if trade is not None:
                        # db_lib.save_array_to_db(arr_objects=arr_objects, start_transaction=True)
                        Command.push_new_trade(trade)

            exchange.last_sync_time = now_time  # .astimezone(datetime.timezone.utc)
            # todo: проверить а произойдет ли запись, учитывая что открыт цикл по биржам?
            exchange.save()
            logger.debug(f"{exchange} completed")
        except Exception as ex:
            msg = f"{exchange} => ошибка при получении сделок с биржи => {ex}"
            logger.error(msg, exc_info=True)

    @staticmethod
    def process_binance(exchange: UserExchange) -> None:
        """
        Опрос биржи binance (запрос сделок) с использованием ccxt с ключами данного пользователя
        У binance нет возможности загрузить сразу все ордера, обязательно **падла** требует монету
        Поэтому сначала выгружаем оттуда все ненулевые остатки, запихиваем их к нам в БД,
        а потом для всех монет из БД запрашиваем сделки и сохраняем.
        :param exchange: объект биржи пользователя
        :return:
        """
        try:
            logger.debug(f"{exchange.user.username}.{exchange.name} processing")
            now_time = datetime.datetime.now(datetime.timezone.utc)
            if exchange.last_sync_time is None:
                # Если это первая синхронизация - отматываем на месяц назад
                exchange.last_sync_time = now_time - datetime.timedelta(days=30)
            t_since = int(exchange.last_sync_time.timestamp()) * 1000
            exch_ccxt = exch_lib.get_ccxt_exchange(exchange)

            # 1. Читаем остатки
            logger.debug("Получаем остатки по монетам с кошелька биржи")
            base_coins = []
            balances = exch_ccxt.fetchBalance()
            # tickers = exch_ccxt.fetchTickers()
            # Из всех прочитанных остатков выбираем только монеты с ненулевыми остатками
            for balance in balances['info']['balances']:
                total = float(balance['free']) + float(balance['locked'])
                if total != 0:
                    base_coins.append(balance['asset'])
                    # print(f"{balance['asset']} : {total}")

            # 2. Читаем активные сделки из БД.
            # Если встречаются монеты, которых нет в base_coins - сохраняем туда
            # Уникальные котируемые монеты сохраняем в quote_coins
            quote_coins = settings.BINANCE_BASE_COINS.copy()
            for deal in Deal.objects.filter(active=True):       #  exchange=exchange,
                if deal.coin_pair.coin_base.ticker not in base_coins:
                    base_coins.append(deal.coin_pair.coin_base.ticker)
                if deal.coin_pair.coin_quote.ticker not in quote_coins:
                    quote_coins.append(deal.coin_pair.coin_quote.ticker)

            # 3. Синхронизируем спотовые ордера для загруженных монет
            logger.debug("Для каждой базовой монеты проверяем наличие новых сделок")
            for coin_base in base_coins:
                for coin_quote in quote_coins:
                    pair = f"{coin_base}{coin_quote}"
                    logger.debug(f"{pair} : проверяем наличие новых сделок")
                    try:
                        ccxt_trades = exch_ccxt.fetch_my_trades(symbol=pair, since=t_since)
                    except BadSymbol as ex:
                        ccxt_trades = []
                        logger.debug(ex)
                    # Сохраняем полученный массив в БД поштучно
                    if len(ccxt_trades) > 0:
                        ccxt_trades = trade_logic.sort_trades_dictionary(trades=ccxt_trades, sort_field='datetime')
                        for ccxt_trade in ccxt_trades:
                            trade, arr_objects = trade_logic.load_from_trade_ccxt_spot(exchange, ccxt_trade)
                            if trade is not None:
                                db_lib.save_array_to_db(arr_objects=arr_objects, start_transaction=True)
                                Command.push_new_trade(trade)

            exchange.last_sync_time = now_time  # .astimezone(datetime.timezone.utc)
            exchange.save()
            logger.debug(f"{exchange.user.username}.{exchange.name} completed")
        except Exception as ex:
            msg = f"{exchange}:{pair} => ошибка при получении сделок с биржи => {ex}"
            logger.error(msg, exc_info=True)

    @staticmethod
    def push_new_trade(trade: Trade) -> None:
        rmessage = RMessageTrade()
        rmessage.load_from_trade(trade)
        redis_server.push_msg_to_queue(settings.REDIS_NEW_TRADE_ARRIVED, rmessage.get_json())

