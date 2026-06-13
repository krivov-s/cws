from django.conf import settings
# from django.db.models import Subquery

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['stream_quotes']
from logging import config
config.dictConfig(settings.LOGGING)

# from pybit.spot import HTTP as bybit_spot
# from pybit.unified_trading import HTTP as bybit_spot
from django.core.management.base import BaseCommand
import time
import datetime
from core.redis import redis_global as redis_server
# from core.redis.redis_message_telegram import RMessageTelegram
from core.models import CoinPair, Deal
import core.common.exch_lib as exch_lib
import core.ws.ws_bybit as ws_bybit
import core.ws.ws_huobi as ws_huobi
import core.ws.ws_binance as ws_binance
import core.ws.ws_okx as ws_okx
import core.common.bybit as bybit_lib
from core.common.linux_signals import LinuxSignals

# from common_lib import errors
# import pybit
# from common_lib import security
# from core.models import UserExchange

import logging
logger = logging.getLogger(__name__)

# from django.common_lib import timezone
# from django.conf import settings
# from django.contrib.auth.models import User
# from core.models import UserExchange
# from core.models import Trade
# from django.db import transaction
# import core.common.exch_lib as exch_lib


class Command(LinuxSignals, BaseCommand):
    help = 'Получение on-line котировок с бирж и запись их в redis'

    def __init__(self):
        super(Command, self).__init__()
        # self.user = ''
        # self.passwd = ''
        # self.current_user = None
        self.exchange_list: str = ''
        self.rebuild_interval: int = 24
        self.rebuild_on_start: bool = False
        self.exchange_names = []
        self.markets = []
        self.binance = None
        self.bybit = None
        self.okx = None
        self.huobi = None

    def add_arguments(self, parser):
        # parser.add_argument('-i', '--interval', type=int, help=u'Интервал опроса в секундах', default=15)
        # parser.add_argument('-u', '--user', type=str, help=u'user (его ключи будут использоваться для обращения к биржам)')
        # parser.add_argument('-p', '--passwd', type=str, help=u'pass')
        parser.add_argument('-e', '--exchanges',
                            type=str,
                            help='Список бирж для подписок. Последовательность важна: именно в этом порядке'
                                 'будет осуществляться опрос бирж для получения котировок.',
                            default='binance,okx')
        parser.add_argument('-m', '--markets',
                            type=str,
                            help='Рынки (spot,futures)',
                            default='spot')
        parser.add_argument('-r', '--rebuild_interval',
                            type=int,
                            help='Интервал времени в часах, после которого будет заново произведен опрос'
                                 'бирж для распределения монет по биржам - откуда брать котировки',
                            default='24')
        parser.add_argument('-s', '--rebuild_on_start',
                            type=str,
                            help='Перераспределение монет по биржам при старте, 1 - да, 0 - нет',
                            default=False)
        # # необязательный аргумент
        # parser.add_argument('-g',
        #                     '--group',
        #                     type=str,
        #                     help=u'Наименование группы клиентов для опроса. '
        #                          u'Если не задано - все зарегистрированные пользователи',
        #                     default='')

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return
        # self.user = options['user']
        # self.passwd = options['passwd']
        self.exchange_list = options['exchanges']
        self.markets = options['markets']
        if type(self.markets) is str:
            self.markets = [self.markets]
        # self.exchange_list = 'binance'
        # tmp = str(options['rebuild_on_start']).lower()
        self.rebuild_on_start = False if options['rebuild_on_start'].lower() in ("false", "no", "0", "-1") else True
        self.rebuild_interval = options['rebuild_interval']
        self.exchange_names = self.exchange_list.split(",")
        # Проверяем, что переданы корректные имена бирж
        for exchange_name in self.exchange_names:
            # if exchange_name not in settings.SUPPORTED_EXCHANGES:
            if exch_lib.is_global_exchange_active(exchange_name) is False:
                raise Exception(f"Биржа {exchange_name} не поддерживается")

        # res_val, msg_or_user = security.check_create_user(name=self.user,
        #                                                   password=self.passwd,
        #                                                   telegram_id=0,
        #                                                   chat_id=0,
        #                                                   force_create=False)
        # if res_val is False:
        #     logger.error(f"Ошибка аутентификации: {msg_or_user}")
        #     return
        # else:
        #     self.current_user = msg_or_user

        # if self.rebuild_pairs() is False:
        #     return False

        msg = f"Запуск процесса получения котировок. " \
              f"Перераспределение монет по биржам - каждые {self.rebuild_interval} ч. " \
              f"Количество бирж: {len(self.exchange_names)}. " \
              f"Спиок и порядок бирж: {self.exchange_list}"
        logger.info(msg)

        try:
            # self.setup_linux_signals()
            if self.rebuild_on_start:
                redis_server.set_new_pair_flag(False)
                if self.rebuild_pairs() is False:
                    return
            if self.start_streams() is False:
                return
            dt_start = datetime.datetime.now()
            while True:
                redis_server.notify_watchdog(settings.REDIS_WATCHDOG_STREAM_QUOTES)
                dt_now = datetime.datetime.now()
                dt_diff = dt_now - dt_start
                hours_passed = dt_diff.seconds // 3600
                if hours_passed >= self.rebuild_interval:
                    if self.restart() is False:
                        return
                    dt_start = datetime.datetime.now()
                else:
                    if redis_server.is_system_state_running() is False or self.signal_exit is True:
                        logger.info(f"Получена команда на остановку")
                        break
                    if redis_server.get_new_pair_flag() is True:
                        logger.info(f"Получена информация о поступлении новых торговых пар.")
                        if self.restart() is False:
                            return
                            # Сбрасываем флаг
                        redis_server.set_new_pair_flag(False)
                    time.sleep(1)

            msg = f"Процесс получения котировок остановлен"
            logger.info(msg)
        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
            self.stop_streams()
        except Exception as ex:
            msg = str(type(ex).__name__)
            if str(ex) != "":
                msg = msg + ":" + str(ex)
            logger.error(f"Процесс получения которовок завершается с ошибкой: {msg}", exc_info=True)
            self.stop_streams()

    def restart(self) -> bool:
        # logger.info("Перезапуск сервиса и перепривязка торговых пар к биржам")
        self.stop_streams()
        if self.rebuild_pairs() is False:
            return False
        if self.start_streams() is False:
            return False
        return True

    def rebuild_pairs(self) -> bool:
        """
        Получение списка всех зарегистрированных валютных пар, по которым есть открытые позиции,
        затем получение котировок для них с бирж
        """
        try:
            logger.info(f"Обновление привязки торговых пар к биржам-источникам котировок")
            # 1. Очищаем все пары
            pairs = CoinPair.objects.all()
            if len(pairs) > 0:
                for pair in pairs:
                    pair.quote_exchange = ""
                CoinPair.objects.bulk_update(pairs, ['quote_exchange'])
                logger.info(f"Все существующие привязки торговых пар к биржам-источникам котировок сброшены")
            else:
                logger.info(f"В системе не зарегистрированы торговые пары.")
                return True

            # 2. Идем в цикле по биржам и анализируем пары, которые есть в наличии
            for exchange_name in self.exchange_names:
                # res, o_exchange = UserExchange.find_exchange_for_user(self.current_user.id, exchange_name)
                # if res is None or res is False:
                #     raise Exception(o_exchange)
                arr_symbols = []
                if exchange_name == settings.EXCHANGE_BYBIT:
                    symbols = bybit_lib.get_instruments()
                    for symbol in symbols:
                        arr_symbols.append(f"{symbol['baseCoin']}/{symbol['quoteCoin']}")
                else:
                    ccxt_exchange = exch_lib.get_ccxt_exchange_public(exchange_name)
                    ccxt_exchange.options['fetchMarkets'] = self.markets
                    tickers = ccxt_exchange.load_markets()
                    if tickers is not None and len(tickers) > 0:
                        arr_symbols = tickers.keys()
                    else:
                        logger.error(f"Запрос к бирже {exchange_name} вернул пустой список символов")
                    # if ccxt_exchange.has['fetchTickers']:
                    #     tickers = ccxt_exchange.fetch_tickers()
                    #     if tickers is not None and len(tickers) > 0:
                    #         arr_symbols = tickers.keys()
                    #     else:
                    #         logger.error(f"Запрос к бирже {exchange_name} вернул пустой список символов")
                    # else:
                    #     logger.error(f"Для биржи {exchange_name} не удалось получить список символов")
                if len(arr_symbols) > 0:
                    Command.__process_symbols(arr_symbols, exchange_name)

            # 3. Проверяем, что по итогу не осталось непривязанных торговых пар
            pairs = CoinPair.objects.filter(quote_exchange="")
            empty_count = pairs.count()
            if empty_count == 0:
                logger.info("Привязка торговых пар к биржам успешно завершена")
                redis_server.push_msg_to_admin_tg("Привязка торговых пар к биржам успешно завершена")
                return True
            else:
                # Проверим, есть ли по непривязанным парам хоть одна сделка, если есть - напишем админу
                deals = Deal.objects.filter(active=True, coin_pair__in=pairs.values_list("id"))
                if len(deals) > 0:
                    pairs_str = ""
                    for pair in pairs:
                        pairs_str = pairs_str + pair.symbol + ";"
                    msg = (f"Привязка торговых пар к биржам завершена не полностью. "
                           f"Не привязанных пар: {empty_count} ===> {pairs_str}")
                    logger.info(msg)
                    redis_server.push_msg_to_admin_tg(msg)

                return True
        except BaseException as ex:
            logger.error(f"Ошибка обновления привязки: {ex}", exc_info=True)
            return False

    def start_streams(self) -> bool:
        for exchange_name in self.exchange_names:
            if exchange_name == settings.EXCHANGE_BINANCE:
                self.start_binance_stream()
            elif exchange_name == settings.EXCHANGE_BYBIT:
                self.start_bybit_stream()
            elif exchange_name == settings.EXCHANGE_OKX:
                self.start_okx_stream()
            elif exchange_name == settings.EXCHANGE_HUOBI:
                self.start_huobi_stream()
            else:
                raise Exception(f"В системе не реализована подписка на котировки с биржи {exchange_name}")
        return True

    def stop_streams(self):
        logger.info("Останавливаем потоки данных")

        def check_and_close(ws_object):
            if ws_object is not None and ws_object.is_connected():
                # if ws_object is not None and ws_object.ws is not None:
                ws_object.ws.close()

        check_and_close(self.binance)
        check_and_close(self.bybit)
        check_and_close(self.okx)
        check_and_close(self.huobi)
        self.binance = None
        self.bybit = None
        self.okx = None
        self.huobi = None
        #
        # if self.binance is not None and self.binance.ws is not None:
        #     self.binance.ws.close()
        #     self.binance = None
        #
        # if self.bybit is not None and self.bybit.ws is not None:
        #     self.bybit.ws.close()
        #     self.bybit = None
        #
        # if self.okx is not None and self.okx.ws is not None:
        #     self.okx.ws.close()
        #     self.okx = None
        #
        # if self.huobi is not None and self.huobi.ws is not None:
        #     self.huobi.ws.close()
        #     self.huobi = None

    @staticmethod
    def __process_symbols(arr_symbols: [], exchange_name: str) -> None:
        qry_pairs = (CoinPair.objects
                     .select_related('coin_base', 'coin_quote')
                     .filter(quote_exchange="")
                     .all())
        if len(qry_pairs) > 0:
            pairs_to_save = []
            for pair in qry_pairs:
                if pair.symbol in arr_symbols:
                    pair.quote_exchange = exchange_name
                    pairs_to_save.append(pair)
            for pair in pairs_to_save:
                pair.save()

    def start_binance_stream(self):
        symbols = []
        for pair in CoinPair.objects\
                .select_related('coin_base', 'coin_quote')\
                .filter(quote_exchange=settings.EXCHANGE_BINANCE):
            symbols.append(pair.coin_base.ticker+pair.coin_quote.ticker)
        if len(symbols) > 0:
            self.binance = ws_binance.WsBinance("binance_1")
            self.binance.connect()
            time.sleep(3)
            if self.binance.is_connected():
                self.binance.make_subscriptions(symbols)
                logger.info(f"Успешная подписка на binance. Кол-во торговых пар: {len(symbols)}.")
            else:
                logger.error(f"Почему-то не установлено соединение с binance после вызова connect!")
        else:
            logger.info("Отсутствуют торговые пары, привязанные к binance")

    def start_bybit_stream(self):
        symbols = []
        for pair in CoinPair.objects\
                .select_related('coin_base', 'coin_quote')\
                .filter(quote_exchange=settings.EXCHANGE_BYBIT):
            symbols.append(f"{pair.coin_base.ticker}{pair.coin_quote.ticker}")
        if len(symbols) > 0:
            self.bybit = ws_bybit.WsBybit("bybit_1")
            self.bybit.connect()
            time.sleep(3)
            self.bybit.make_subscriptions(symbols)
            logger.info(f"Успешная подписка на {settings.EXCHANGE_BYBIT}. Кол-во торговых пар: {len(symbols)}.")
        else:
            logger.info("Отсутствуют торговые пары, привязанные к bybit")

    def start_okx_stream(self):
        symbols = []
        for pair in CoinPair.objects\
                .select_related('coin_base', 'coin_quote')\
                .filter(quote_exchange=settings.EXCHANGE_OKX):
            symbols.append(f"{pair.coin_base.ticker}-{pair.coin_quote.ticker}")
        if len(symbols) > 0:
            self.okx = ws_okx.WsOkx("okx_1")
            self.okx.connect()
            time.sleep(3)
            self.okx.make_subscriptions(symbols)
            logger.info(f"Успешная подписка на {settings.EXCHANGE_OKX}. Кол-во торговых пар: {len(symbols)}.")
        else:
            logger.info("Отсутствуют торговые пары, привязанные к okx")

    def start_huobi_stream(self):
        symbols = []
        for pair in CoinPair.objects\
                .select_related('coin_base', 'coin_quote')\
                .filter(quote_exchange=settings.EXCHANGE_HUOBI):
            symbols.append(pair.coin_base.ticker+pair.coin_quote.ticker)
        if len(symbols) > 0:
            self.huobi = ws_huobi.WsHuobi("huobi_1")
            self.huobi.connect()
            time.sleep(3)
            self.huobi.make_subscriptions(symbols)
            logger.info(f"Успешная подписка на {settings.EXCHANGE_HUOBI}. Кол-во торговых пар: {len(symbols)}.")
        else:
            logger.info("Отсутствуют торговые пары, привязанные к huobi")


# if self.group_name != '':
#     msg = f"Итерация по группе клиентов пока не релаизована. Запуск цикла по всем клиентам."
#     logger.info(msg)
# begin = time.time()
# # Цикл по пользователям
# for user in User.objects.all():
#     # Цикл по биржам, зарегистрированным для данного пользователя
#     for exchange in UserExchange.objects.filter(user=user):
#         if settings.EXCHANGE_KEYS[exchange.name]['lib'] == 'ccxt':
#             # Осуществляем опрос биржи с использованием ccxt с ключами данного пользователя
#             logger.debug(f"{user.username}.{exchange.name} processing")
#             now_time = datetime.datetime.utcnow()
#             if exchange.last_sync_time is None:
#                 # Если это первая синхронизация - отматываем на месяц назад
#                 exchange.last_sync_time = now_time - datetime.timedelta(days=30)
#
#             t_since = int(exchange.last_sync_time.timestamp()) * 1000
#             exch_ccxt = exch_lib.get_ccxt_exchange(exchange)
#             trades = exch_ccxt.fetchMyTrades(since=t_since)
#             # Запись в БД выполняем в транзакции
#             with transaction.atomic():
#                 orders = Trade.ccxt_spot_trades_to_orders(exchange, trades, self.current_user)
#                 for order in orders:
#                     order.save()
#                 exchange.last_sync_time = now_time
#                 # todo: проверить а произойдет ли запись, учитывая что открыт цикл по биржам?
#                 exchange.save()
#
#             logger.debug(f"{user.username}.{exchange.name} completed")
#
# # Цикл на кол-во секунд в установленном интервале опроса,
# # каждую секунду проверяем не нужно ли завершить поток и выйти
# end = time.time()
# passed = end - begin
# # Пауза на то кол-во секунд, которое нужно чтобы с предыдущего вызова прошло self.interval секунд
# if passed < self.interval:
#     time.sleep(self.interval - passed)
#
