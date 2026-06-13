from decimal import Decimal

import pandas as pd
from django.db.models import Count, Sum

from core.models import Deal
from core.models import Trade
from datetime import datetime
from django.conf import settings
import logging
logger = logging.getLogger(__name__)
from django.db.models import F
# from django_pandas.io import read_frame
# from core.models import Trade
# from core.models import CoinPair
# from tgbot.models import TelegramUser


def build_df_deals(user_id: int, coin: str = "") -> pd.DataFrame:
    """
    Построение pandas.DataFrame по активным сделкам пользователя. Поля DataFrame:
    id, user_name, coin_pair, exchange_name, active,
    rate_open, volume_open, volume_close, volume,
    comission_open, comission_close, pnl_fixed,
    current_quote, current_sum, current_pnl_val, current_pnl_prc
    :param user_id: идентификатор пользователя django
    :param coin: тикер монеты, если не указан - берутся все активные торговые пары пользователя
    :return: DataFrame
    """
    filter_args = {'portfolio__user_id': user_id, 'active': True}
    if len(coin) > 0:
        filter_args['coin_pair__coin_base__ticker'] = coin
    queryset = Deal.objects\
        .select_related('coin_pair', 'coin_pair__coin_base', 'coin_pair__coin_quote', 'portfolio', 'portfolio__user')\
        .filter(**filter_args)\
        .order_by('portfolio__name')
    if len(coin) > 0:
        queryset = queryset.order_by('coin_pair__coin_base__ticker')

    df = pd.DataFrame()
    for deal in queryset:
        pnl_current = deal.pnl_current
        row = {
            'id': deal.id,
            'user_name': deal.portfolio.user.username,
            'portfolio_name': deal.portfolio.name,
            'coin_pair': deal.coin_pair.symbol,
            'active': deal.active,
            'rate_open': round(deal.rate_open, settings.DIGITS_IN_COINS),
            'volume_open': round(deal.volume_open, settings.DIGITS_IN_COINS),
            'volume_close': round(deal.volume_close, settings.DIGITS_IN_COINS),
            'volume': round(deal.volume, settings.DIGITS_IN_COINS),
            'sum_open': round(deal.volume * deal.rate_open, settings.DIGITS_IN_COINS),
            'comission_open': round(deal.comission_open, settings.DIGITS_IN_COINS),
            'comission_close': round(deal.comission_close, settings.DIGITS_IN_COINS),
            'pnl_fixed': round(deal.pnl, settings.DIGITS_IN_COINS),
            'current_quote': round(pnl_current.quote, settings.DIGITS_IN_COINS),
            'current_sum': round(deal.volume * pnl_current.quote, settings.DIGITS_IN_COINS),
            'current_pnl_val': round(pnl_current.pnl_val, settings.DIGITS_IN_COINS),
            'current_pnl_prc': round(pnl_current.pnl_prc, settings.DIGITS_IN_PRC)
        }
        new_df = pd.DataFrame([row])
        df = pd.concat([df, new_df], axis=0, ignore_index=True)
    return df


def build_df_trades(user_id: int, coin: str, date_1: datetime, date_2: datetime) -> pd.DataFrame:
    filter_args = {'exchange__user_id': user_id}
    if len(coin) > 0:
        filter_args['deal__coin_pair__coin_base__ticker'] = coin
    if date_1 != datetime.min:
        filter_args['trade_time__gte'] = date_1
    if date_2 != datetime.min:
        filter_args['trade_time__lte'] = date_2
    queryset = Trade.objects\
        .select_related('deal', 'deal__coin_pair', 'deal__coin_pair__coin_base',
                        'deal__coin_pair__coin_quote',
                        'deal__portfolio', 'deal__portfolio__user',
                        'exchange', 'fee_coin')\
        .filter(**filter_args)\
        .order_by('deal_id', 'trade_time')
    # if len(coin) > 0:
    #     queryset = queryset.order_by('coin_pair__coin_base__ticker')

    df = pd.DataFrame()
    for trade in queryset:
        pnl_current = trade.deal.pnl_current
        row = {
            'id': trade.id,
            'user_name': trade.exchange.user.username,
            'exchange_name': trade.exchange.name,
            'portfolio_name': trade.deal.portfolio.name,
            'coin_pair': trade.deal.coin_pair.symbol,
            'exchange_trade_id': trade.trade_id,
            'trade_time': trade.trade_time,
            'volume': round(trade.volume, settings.DIGITS_IN_COINS),
            'trade_dir': trade.trade_dir,
            'trade_type': trade.trade_type,
            'rate': round(trade.rate, settings.DIGITS_IN_COINS),
            'total_sum': round(trade.volume * trade.rate, settings.DIGITS_IN_COINS),
            'fee_value': round(trade.fee_value, settings.DIGITS_IN_COINS),
            'fee_coin': trade.fee_coin.ticker if trade.fee_coin is not None else "",
            'pnl_fixed': round(trade.pnl, settings.DIGITS_IN_COINS),
            'source': trade.source,
            'deal_id': trade.deal.id,
            'deal_active': trade.deal.active,
            'deal_rate_open': round(trade.deal.rate_open, settings.DIGITS_IN_COINS),
            'deal_volume_open': round(trade.deal.volume_open, settings.DIGITS_IN_COINS),
            'deal_volume_close': round(trade.deal.volume_close, settings.DIGITS_IN_COINS),
            'deal_comission_open': round(trade.deal.comission_open, settings.DIGITS_IN_COINS),
            'deal_comission_close': round(trade.deal.comission_close, settings.DIGITS_IN_COINS),
            'current_quote': round(pnl_current.quote, settings.DIGITS_IN_COINS)
        }
        new_df = pd.DataFrame([row])
        df = pd.concat([df, new_df], axis=0, ignore_index=True)
    return df


def build_df_portfolios(user_id: int, portfolio_name: str = "") -> pd.DataFrame | None:
    df_deals = build_df_deals(user_id)
    if len(df_deals) == 0:
        return None

    df_portfolios = df_deals.groupby(['portfolio_name'])[['sum_open', 'current_sum', 'current_pnl_val']].sum()
    df_portfolios['current_pnl_prc'] = (df_portfolios['current_pnl_val']/df_portfolios['sum_open']*Decimal(100))
#    df_portfolios['current_pnl_prc'] = df_portfolios['current_pnl_prc'].round(2)
    return df_portfolios

# # Добавляем недостающие столбцы
    # df['deal_volume'] = 0.0
    # df['rate_open'] = 0.0
    # df['val_open'] = 0.0
    # df['current_rate'] = 0.0
    # df['fixed_pnl'] = 0.0
    #
    # if len(df) > 0:
    #     tickers = dict()
    #     # Получаем с биржи по-умолчанию текущие котировки
    #     # exch = exch_lib.get_ccxt_exchange(dj.crypto_w.params.default_exchange)
    #     # для каждой строки фрейма добавляем недостающие данные
    #     for id, row in df.iterrows():
    #         # id - это индекс фрейма, в нашем случае - значение столбца id
    #         # row - строка фрейма (без индекса), в нашем случае - столбцы начиная с coin_id
    #         # получаем параметры сделки
    #         pair = row["coin"] + '/USDT'
    #         exchange = row['exchange']
    #
    #         # Отключенные биржи пропускаем
    #         if (params.exchange_keys[exchange]['is_active'] == True):
    #             if (not exchange in tickers):
    #                 exch = exch_lib.get_ccxt_exchange(exchange)
    #                 prices = exch.fetchTickers()
    #                 tickers[exchange] = prices
    #
    #             if (pair in tickers[exchange]):
    #                 df.at[id, 'current_rate'] = float(tickers[exchange][pair]['close'])
    #             elif (pair + ":USDT" in tickers[exchange]):
    #                 df.at[id, 'current_rate'] = float(tickers[exchange][pair + ":USDT"]['close'])
    #
    #             deal_params = db_lib.get_deal_params(id, conn)
    #             df.at[id, 'deal_volume'] = float(deal_params.deal_volume)
    #             df.at[id, 'rate_open'] = float(deal_params.rate_open)
    #             df.at[id, 'fixed_pnl'] = float(deal_params.PnL)
    #
    #     # Для всего фрейма (всего набора записей) рассчитываем
    #     #  - общую стоимость на момент открытия сделки
    #     df['val_open'] = df['deal_volume'] * df['rate_open']
    #     #  - текущие стоимости и  PnL
    #     df['current_val'] = df['current_rate'] * df['deal_volume']
    #     df['current_pnl'] = (df['current_rate'] - df['rate_open']) * df['deal_volume']
    #     df['current_pnl_prc'] = (df['current_rate'] - df['rate_open']) * 100 / df['rate_open']
