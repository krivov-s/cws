from django.conf import settings
import ccxt
from core.models import UserExchange
from datetime import datetime, timezone
import core.common.bybit_http_mgr as bybit_api
# import core.common.bybit as bybit
# from core.models import Trade
# from django.contrib.auth.models import User

import logging
logger = logging.getLogger(__name__)


def is_exists(exch_name: str) -> bool:
    if exch_name not in settings.SUPPORTED_EXCHANGES:
        return False
    else:
        return True


def is_global_exchange_active(exch_name: str):
    try:
        return settings.SUPPORTED_EXCHANGES[exch_name]['is_active']
    except KeyError:
        return False


def get_ccxt_exchange_public(exchange_name: str):
    if not is_global_exchange_active(exchange_name):
        raise Exception(f"Работа с биржей {exchange_name} отключена")

    exchange_class = getattr(ccxt, exchange_name)
    ccxt_exch = exchange_class()

    hostname = settings.SUPPORTED_EXCHANGES[exchange_name]['hostname']
    if hostname != "":
        ccxt_exch.hostname = hostname

    return ccxt_exch


def get_ccxt_exchange(exchange: UserExchange):
    if not is_global_exchange_active(exchange.name):
        raise Exception(f"Работа с биржей {exchange.name} отключена")

    if len(exchange.api_key) <= 0:
        raise Exception(f"У биржи {exchange.name} не задан API-key. Опрос сделок не осуществляется.")

    if len(exchange.sec_key) <= 0:
        raise Exception(f"У биржи {exchange.name} не задан SEC-key. Опрос сделок не осуществляется.")

    exchange_class = getattr(ccxt, exchange.name)
    ccxt_exch = exchange_class({                # ←------- you're instantiating the exchange here once
        'apiKey': exchange.api_key,
        'secret': exchange.sec_key,
        'password': exchange.passwd
    })

    hostname = settings.SUPPORTED_EXCHANGES[exchange.name]['hostname']
    if hostname != "":
        ccxt_exch.hostname = hostname

    return ccxt_exch


def load_ccxt_binance_balances(exch) -> []:
    """
    Считывание ненулевых балансов с binance с помощью библиотеки ccxt
    :param exch:
    :return:
    """
    binance_coins = []
    balances = exch.fetchBalance()
    for balance in balances['info']['balances']:
        total = float(balance['free']) + float(balance['locked'])
        if total != 0:
            print(f"binance {balance['asset']} : {total}")
            binance_coins.append(balance['asset'])
    return binance_coins


# def load_current_price(symbol: str, exchange: UserExchange):
#     if exchange.name == "bybit":
#         cur_prc = bybit.load_current_price(f"{symbol}USDT")
#         res = cur_prc
#     else:
#         ccxt_exch = get_ccxt_exchange(exchange)
#         cur_prc = ccxt_exch.fetchTicker(f"{symbol}/USDT")
#         res = cur_prc['last']
#     return res
#
