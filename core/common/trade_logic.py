from datetime import datetime, timezone
from decimal import *
import json
from django.conf import settings
from django.db import transaction
# from django.contrib.auth.models import User
from django.db.models import F
# from django.db.models import Q
from core.models import Coin
from core.models import CoinPair
from core.models import Deal
from core.models import Trade
from core.models import UserExchange
from core.models import UserPortfolio
from core.models import UserWallet
from core.models import WalletTransaction
from core.redis.redis_global import get_quote
from core.redis import redis_global as redis_server

import logging
logger = logging.getLogger(__name__)


class Source:
    CCXT = 'ccxt'
    PYBIT = 'pybit'
    DATA_LOADER = 'data_loader'
    TELEGRAM = 'telegram'
    MANUAL = 'manual'


def process_trade(exchange: UserExchange,
                  portfolio: UserPortfolio | None,
                  coin_pair_symbol: str,
                  trade_id: str,
                  trade_time: datetime,
                  volume: Decimal,
                  trade_dir: str,
                  trade_type: str,
                  rate: Decimal,
                  fee_value: Decimal,
                  fee_coin_symbol: str,
                  source: str,
                  check_trade_id_existance: bool = True,
                  save_all=False) -> (Trade, []):
    """
    Метод осуществляет создание нового или изменение существующего трейда (поиск существующего - по trade_id).
    Одновременно, при необходимости, будут созданы объекты Coin, CoinPair, Deal.
    Все числовые значения округляются то числа знаков в соответствии с настройкой settings.DIGITS_IN_COINS.
    :param exchange: Биржа, с которой прилетел трейд
    :param portfolio: Портфель, в котром нужно учесть данный трейд. Если не указан - будет осуществлен его поиск по алгоритму
    :param coin_pair_symbol: Торговый символ, например BTC/USDT
    :param trade_id: Уникальный идентификатор трейда с биржи, если отсутствует - будет сформирован автоматически
    :param trade_time: Дата/время заключения трейда строго в формате YYYY-MM-DD HH:MM:SS
    :param volume: Объем трейда
    :param trade_dir: Направление трейда BUY/SELL
    :param trade_type: Тип трейда OPEN/CLOSE
    :param rate: Курс сделки
    :param fee_value: Размер комиссии
    :param fee_coin_symbol: Монета комиссии
    :param source: Источник, откуда прилетела запись. Варианты - data_loader, manual, telegram и др.
    :param check_trade_id_existance: Проверка существования такого же трейда в БД по trade_id
    :param save_all: сохранять все созданные объекты0
    :return: Кортеж (созданный/измененный объект Trade, массив всех созданных объектов (включая Trade)) для сохранения
    """

    # Если trade_id не задан - генерим его из параметров трейда
    # trade_id != trade_id - это проверка на NaN
    logger.debug("============ process_trade started ============")

    if trade_id is None or trade_id != trade_id or trade_id == "":
        tmp = trade_time.year * 10000000000 + \
              trade_time.month * 100000000 + \
              trade_time.day * 1000000 + \
              trade_time.hour * 10000 + \
              trade_time.minute * 100 + \
              trade_time.second
        tmp /= 10000
        tmp += float(volume) * 10000
        # rate может отсутствовать, поэтому сначла проверим наличие
        if rate is not None and rate == rate:
            tmp += float(rate) * 10000
        tmp += sum(bytearray(str(trade_dir).encode('utf-8')))
        tmp += sum(bytearray(str(coin_pair_symbol).encode('utf-8')))
        tmp += exchange.id
        trade_id = str(tmp)

    logger.info(f"Обработка трейда {source}:{exchange.name}:{exchange.user.username} "
                f"{coin_pair_symbol} {trade_dir} {rate} {volume} {trade_time} {trade_id}")

    # Проверяем, может ордер с таким trade_id уже существует?
    if check_trade_id_existance:
        trade = Trade.find_trade_by_trade_id(trade_id, exchange)
        if trade is not None:
            # Если трейд уже существует - значит выходим, ничего делать не нужно
            logger.info(f"----- Трейд с таким trade_id уже существует в БД.")
            return None, []

    trade = Trade()
    trade.init_attrs()
    trade.exchange = exchange
    trade.trade_id = trade_id
    # # В БД сохраняем всегда время UTC !!!
    # datetime_local = datetime.strptime(row[COL_DATE], '%Y-%m-%dT%H:%M:%S.%fZ')
    # trade.order_time = datetime_local  # datetime_local.replace(tzinfo=timezone.utc).astimezone(tz=None)
    # trade.order_time = row[COL_DATE] # datetime.strptime(row[0],'%Y-%m-%d %H:%M:%S')
    trade.trade_time = trade_time.replace(tzinfo=timezone.utc)  # .astimezone(tz=None)
    trade.volume = round(Decimal(volume), settings.DIGITS_IN_COINS)
    trade.trade_dir = Trade.ORDER_DIR_BUY if trade_dir.upper() in ("КУПИТЬ", "BUY") else Trade.ORDER_DIR_SELL

    if trade_type is None or trade_type == '':
        trade.trade_type = Trade.ORDER_TYPE_OPEN if trade.trade_dir == Trade.ORDER_DIR_BUY else Trade.ORDER_TYPE_CLOSE
    else:
        trade.trade_type = Trade.ORDER_TYPE_OPEN if trade_type.upper() in ("ОТКРЫТИЕ", "OPEN") else Trade.ORDER_TYPE_CLOSE

    trade.rate = round(Decimal(rate), settings.DIGITS_IN_COINS)
    trade.fee_value = round(Decimal(fee_value), settings.DIGITS_IN_COINS)
    trade.pnl = Decimal(0)
    trade.source = source

    # ------------------------------------------------------------------------------------------------------------------
    # Разбираемся со сделкой и, соответственно, с торговой парой
    # ------------------------------------------------------------------------------------------------------------------
    # 1. В этот временный массив запишем все вновь созданные объекты, чтобы потом их сохранить в одной транзакции
    arr_to_save = []

    # 2. Проверяем торговую пару
    if len(coin_pair_symbol) > 0:
        logger.debug("Проверка торговой пары")
        o_coin_pair = CoinPair.get_coin_pair(coin_pair_symbol, False)
        if o_coin_pair is None:
            # Новая торговая пара - создаем
            o_coin_pair = CoinPair()
            o_coin_pair.set_coins(coin_pair_symbol)
            # не забываем указать биржу, с которой будут браться котировки по этой паре
            o_coin_pair.quote_exchange = exchange.name
            arr_to_save.append(o_coin_pair)
    else:
        raise Exception("Не задана торговая пара!")

    # 3. Определяемся с монетой комиссии, при необходимости - создаем
    if len(fee_coin_symbol) > 0:
        fee_coin_symbol = fee_coin_symbol.upper()
        if fee_coin_symbol == o_coin_pair.coin_base.ticker:
            trade.fee_coin = o_coin_pair.coin_base
        elif fee_coin_symbol == o_coin_pair.coin_quote.ticker:
            trade.fee_coin = o_coin_pair.coin_quote
        else:
            logger.debug("Проверка и создание монеты комиссии")
            trade.fee_coin = Coin.check_add_coin(fee_coin_symbol)
            arr_to_save.append(trade.fee_coin)
    else:
        trade.fee_coin = None

    # 4. ===== Ищем сделку, при отсутствии - создаем. =====
    if not hasattr(trade, 'deal') or trade.deal is None:
        trade.deal = find_create_deal(o_coin_pair, trade, portfolio)

    if trade.deal.pk is not None:
        # Сделка не новая, потребуется перерасчет
        # todo: ПОДУМАТЬ, КАК ОБХОДИТЬСЯ С СОХРАНЕНИЕМ ОРДЕРОВ В ПРЕДЫДУЩИХ ДАТАХ! ЧТО ДЕЛАТЬ С РАСЧЕТОМ!!!
        # В принципе можно не рассчитывать pnl по каждому ордеру при его сохранении - тогда пофиг что и когда сохранять,
        # но тогда pnl будет рассчитываться при каждом обращении за ним, а это доп. нагрузка.
        # Если есть - пока блокируем сохранение, выдаем ошибку: сохранять задним числом нельзя, полностью нарушится
        # математика в состоявшихся более поздних сделках.
        # На перспективу, если все-таки делать: нужно откатывать все более поздние сделки и последовательно
        # пересохранять их после сохранения текущей, тогда pnl по каждой будет рассчитан корректно.
        if trade.trade_type == Trade.ORDER_TYPE_OPEN:
            # Для сделки на открытие/увеличение позиции:
            # проверяем, а есть ли еще сделки на закрытие позиции позже сохраняемой
            # именно на закрытие позиции, открытие - пофиг, а вот при закрытии идет расчет pnl по сделке.
            # Если есть - пока блокируем сохранение, выдаем ошибку: сохранять задним числом нельзя, полностью нарушится
            # математика в состоявшихся более поздних сделках.
            old_trades = Trade.objects.filter(deal=trade.deal,
                                              trade_type=Trade.ORDER_TYPE_CLOSE,
                                              trade_time__gt=trade.trade_time)
            late_trade_count = old_trades.count()
            if late_trade_count > 0:
                raise Exception(f"Сохранение трейдов на увеличение позиции 'задним числом' запрещено!. Источник: {trade.source} "
                                f"{trade.deal}, "
                                f"Дата/время сделки: {trade.trade_time} "
                                f"Кол-во трейдов с более поздней датой: {late_trade_count}")  # f"Трейды: {old_trades}")

        else:
            # Для сделки на закрытие/уменьшение позиции: не должно быть сделок на открытие позже!
            # Если есть - пока блокируем сохранение, выдаем ошибку: сохранять задним числом нельзя, полностью нарушится
            # математика в состоявшихся более поздних сделках. Например, если в прошлом уменьшить позицию, а потом
            # был трейд на увеличение позиции, то средняя цена уже будет другой, и pnl всех последующих закрытий отъедет.
            # Единственный вариант - это если потом вообще не было сделок на открытие позиции, только закрытие.
            # Тогда достаточно просто убедиться, что текущий остаток позволяет сделать продажу в прошлом.
            if trade.deal.volume >= trade.volume:
                old_trades = Trade.objects.filter(deal=trade.deal,
                                                  trade_type=Trade.ORDER_TYPE_OPEN,
                                                  trade_time__gt=trade.trade_time)
                late_trade_count = old_trades.count()
                if late_trade_count > 0:
                    raise Exception(f"Сохранение трейдов на уменьшение позиции 'задним числом' запрещено, поскольку "
                                    f"позже есть трейды на увеличение позиции! "
                                    f"Источник: {source}, "
                                    f"{trade.deal}, "
                                    f"Дата/время сделки: {trade.trade_time} "
                                    f"Кол-во трейдов на открытие позиции с более поздней датой: {late_trade_count}")
            else:
                raise Exception(f"Объем трейда на закрытие = {trade.volume} больше, чем остаток по позиции = "
                                f"{trade.deal.volume}! "
                                f"Источник: {source}, "
                                f"{trade.deal}, "
                                f"Дата/время сделки: {trade.trade_time}")

    # Получаем все параметры сделки на основании ордеров до даты текущего ордера
    # Все параметры сделки будут перерасчитаны и перезаписаны
    arr_to_save += recalculate_deal_of_this_trade(trade)
    # Добавляем объекты в массив для последующей записи в БД
    arr_to_save.append(trade.deal.wallet_coin_base)
    arr_to_save.append(trade.deal.wallet_coin_quote)
    arr_to_save.append(trade.deal)
    arr_to_save.append(trade)
    # Считаем что мы внутри транзакции, поэтому спокойно пересохраняем сделку.
    # Если транзакция отменится - сохранение сделки тоже отменится
    if save_all is True:
        if len(arr_to_save) > 0:
            if trade is not None and trade.volume > 0:
                save_result = save_trade(arr_to_save, inform_redis_new_pair_if_found=True)
                logger.info("----- Трейд успешно сохранен в БД")
                return trade, save_result.saved_objects
            else:
                raise Exception("Странная ошибка: нулевая сумма трейда.")

    logger.debug("============ process_trade completed ============")
    return trade, arr_to_save


# def find_create_deal(o_coin_pair: CoinPair, user: User, exchange: UserExchange = None) -> Deal:
def find_create_deal(o_coin_pair: CoinPair, trade: Trade, portfolio: UserPortfolio) -> Deal | None:
    """
    Метод осуществляет поиск или создание сделки для данного трейда.
    Параметры сделки не рассчитываются, возвращаются или как есть в БД или нулевые.
    Если задан портфель - ищем только в конкретном портфеле. Не найдено - создаем. Найдено - добавляем.
    :return: Объект Deal, новый или загруженный из БД
    """
    # Поиск незавершенной сделки по монетам.
    logger.debug("========== Поиск незавершенной сделки по торговой паре (find_create_deal) ==========")

    if trade.trade_type == Trade.ORDER_TYPE_OPEN:
        # --------------------------------------------------------------------
        # Открытие позиции / увеличение открытой позиции
        # --------------------------------------------------------------------
        logger.debug("=== Открытие позиции / увеличение открытой позиции ===")
        # Все поиски имеют смысл только для существующей торговой пары, для новой ясен пень ни одной сделки еще нет
        if o_coin_pair.id is not None:
            if portfolio is not None:
                # 1. Ищем сделку в заданном портфеле
                logger.debug("1. Ищем сделку в заданном портфеле")
                deals = Deal.objects.filter(coin_pair=o_coin_pair,
                                            portfolio=portfolio,
                                            active=True)
                if deals.count() > 0:
                    # Если нашли - возвращаем. Не нашли - будем создавать новую сделку в заданном портфеле
                    return deals.first()
            else:
                # 1. Ищем сделку в портфеле по-умолчанию биржи, с которой пришел трейд
                logger.debug("1. Ищем сделку в портфеле по-умолчанию биржи, с которой пришел трейд")
                deals = Deal.objects.filter(coin_pair=o_coin_pair,
                                            portfolio=trade.exchange.default_portfolio,
                                            active=True)
                if deals.count() > 0:
                    # Если нашли - возвращаем.
                    return deals.first()

                # 2. Ищем сделку в других портфелях, кроме портфеля по-умолчанию биржи, с которой пришел трейд
                #    Если таких сделок несколько - берем с минимальным объемом
                logger.debug("2. Ищем сделку в других портфелях, кроме портфеля по-умолчани")
                deals = Deal.objects.annotate(deal_volume=F('volume_open') - F('volume_close'))\
                                    .filter(coin_pair=o_coin_pair,
                                            portfolio__user=trade.exchange.user,
                                            active=True)\
                                    .exclude(portfolio=trade.exchange.default_portfolio)\
                                    .order_by('deal_volume')
                if deals.count() > 0:
                    # Если нашли - возвращаем.
                    return deals.first()

        # 3. Не нашли - будем создавать новую сделку.
        logger.debug("3. Не нашли - будем создавать новую сделку.")
        deal = Deal(coin_pair=o_coin_pair,
                    portfolio=portfolio if portfolio is not None else trade.exchange.default_portfolio,
                    active=True)
        deal.init_calc_attrs()
        deal.active = True
        deal.pnl_levels = json.dumps(settings.DEFAULT_PNL_LEVELS)
        return deal
    else:
        # --------------------------------------------------------------------
        # Закрытие позиции / уменьшение открытой позиции
        # --------------------------------------------------------------------
        logger.debug("=== Закрытие позиции / уменьшение открытой позиции ===")
        if o_coin_pair.id is not None:
            if portfolio is not None:
                # 1. Ищем сделку в заданном портфеле
                logger.debug("1. Ищем сделку в заданном портфеле")
                deals = Deal.objects.annotate(deal_volume=F('volume_open') - F('volume_close'))\
                                    .filter(coin_pair=o_coin_pair,
                                            portfolio=portfolio,
                                            deal_volume__gte=trade.volume,
                                            active=True)
                if deals.count() > 0:
                    # Если нашли - возвращаем.
                    return deals.first()
            else:
                # 1. Ищем сделку в портфеле по-умолчанию биржи, с которой пришел трейд
                #    сумма трейда должна быть меньше или равна остатку по сумме сделки
                logger.debug("1. Ищем сделку в портфеле по-умолчанию биржи, с которой пришел трейд")
                deals = Deal.objects.annotate(deal_volume=F('volume_open') - F('volume_close'))\
                                    .filter(coin_pair=o_coin_pair,
                                            portfolio=trade.exchange.default_portfolio,
                                            deal_volume__gte=trade.volume,
                                            active=True)
                if deals.count() > 0:
                    # Если нашли - возвращаем.
                    return deals.first()
                # 2. Ищем сделку в других портфелях, кроме портфеля по-умолчанию биржи, с которой пришел трейд
                #    Если таких сделок несколько - берем с максимальным объемом
                logger.debug("2. Ищем сделку в других портфелях, кроме портфеля по-умолчанию биржи, с которой пришел трейд")
                deals = Deal.objects.annotate(deal_volume=F('volume_open') - F('volume_close')) \
                    .filter(coin_pair=o_coin_pair,
                            portfolio__user=trade.exchange.user,
                            active=True) \
                    .exclude(portfolio=trade.exchange.default_portfolio) \
                    .order_by('-deal_volume')
                if deals.count() > 0:
                    # Если нашли - возвращаем.
                    return deals.first()

        # --------------------------------------------------------------------
        # 3. Ни один из вариантов не сработал - это ошибка!
        err_msg = f"{o_coin_pair} {trade.trade_dir} => не удалось найти подходящую активную сделку для трейда " \
                  f"(объем сделки >= объему трейда). Возможно есть погрешность в долях за счет комиссий."
        raise Exception(err_msg)

        # --------------------------------------------------------------------
        # 3. Ни один из вариантов не сработал - вообще это ошибка!
        #    Чтобы не терять трейд - будем создавать новую сделку,
        #    и она вообще будет левой и отрицательной.
        # port = portfolio if portfolio is not None else trade.exchange.default_portfolio
        # deal = Deal(coin_pair=o_coin_pair,
        #             portfolio=port,
        #             active=True)
        # deal.init_calc_attrs()
        # deal.active = True
        # deal.pnl_levels = json.dumps(settings.DEFAULT_PNL_LEVELS)
        # return deal
        # --------------------------------------------------------------------


def recalculate_deal_of_this_trade(trade: Trade) -> []:
    """
    Корректирует параметры сделки, к которой привязан данный трейд, а также вычисляет pnl для данного трейда
    :param trade: трейд, который изменяет сделку
    """
    logger.debug("Корректировка параметров сделки, к которой привязан данный трейд (recalculate_deal_of_this_trade)")
    arr_to_save = []
    # Разбираемся с кошельками, если отсутствуют - создаем и сразу пишем в БД. Все равно пригодится потом.
    if not hasattr(trade.deal, 'wallet_coin_base') or trade.deal.wallet_coin_base is None:
        logger.debug("Проверка наличия кошелька базовой монеты")
        trade.deal.wallet_coin_base = UserWallet.check_create_wallet(trade.exchange.user, trade.deal.coin_pair.coin_base.ticker)

    if not hasattr(trade.deal, 'wallet_coin_quote') or trade.deal.wallet_coin_quote is None:
        logger.debug("Проверка наличия кошелька монеты котировки")
        trade.deal.wallet_coin_quote = UserWallet.check_create_wallet(trade.exchange.user, trade.deal.coin_pair.coin_quote.ticker)

    # 1. Текущая сумма сделки в котируемой валюте по накопленному курсу сделки
    deal_sum_quote = round(trade.deal.volume * trade.deal.rate_open, settings.DIGITS_IN_COINS)

    if trade.trade_type == Trade.ORDER_TYPE_OPEN:
        # Сделка на открытие (или увеличение) позиции
        # 2. Рассчитываем суммы трейда с учетом комиссии
        # Принцип учета: в трейдах отдельно видны все суммы, включая комиссии.
        # В сделке объединяем и рассчитываем итог, включая списания комиссии, все что влияет на pnl и на курс
        # Т.е. итоговый pnl по сделке будет уже с учетом комиссии, за исключением ситуации, когда комиссия списывается
        # в третьей валюте - это пока оставляем за кадром.
        trade_sum_clean, trade_volume_clean = calculate_clean_sum_trade_open(trade)
        # 3. Вносим изменения в сделку
        # Если это первый трейд - устанавливаем для всей сделки дату открытия
        if trade.deal.volume_open == 0:
            trade.deal.time_open = trade.trade_time
        trade.deal.volume_open = round(trade.deal.volume_open + trade_volume_clean, settings.DIGITS_IN_COINS)
        trade.deal.comission_open = round(trade.deal.comission_open + trade.fee_value, settings.DIGITS_IN_COINS)
        if trade.deal.volume_open != 0:
            trade.deal.rate_open = round(Decimal((deal_sum_quote + trade_sum_clean) / trade.deal.volume), settings.DIGITS_IN_COINS)

        # 4. Вносим изменения в кошельки
        wt1, arr_to_save_1 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
                                                                            trade.deal.wallet_coin_base,
                                                                            trade_volume_clean,
                                                                            None,
                                                                            trade,
                                                                            trade.source,
                                                                            save_all_changed_objs=False)
        arr_to_save = arr_to_save + arr_to_save_1
        wt2, arr_to_save_2 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
                                                                            trade.deal.wallet_coin_quote,
                                                                            -1 * trade_sum_clean,
                                                                            None,
                                                                            trade,
                                                                            trade.source,
                                                                            save_all_changed_objs=False)
        arr_to_save = arr_to_save + arr_to_save_2

        # trade.deal.wallet_coin_base.balance = round(trade.deal.wallet_coin_base.balance + trade_volume_clean, settings.DIGITS_IN_COINS)
        # trade.deal.wallet_coin_quote.balance = round(trade.deal.wallet_coin_quote.balance - trade_sum_clean, settings.DIGITS_IN_COINS)

        # Разбираемся с монетами комиссии
        if trade.deal.comission_open_coin is None and trade.fee_value > 0:
            trade.deal.comission_open_coin = trade.fee_coin
        elif trade.deal.comission_open_coin is not None and trade.fee_coin is not None:
            if trade.deal.comission_open_coin.id != trade.fee_coin.id:
                msg = f"Открытие сделки {trade.deal.coin_pair.symbol} пользователя {trade.exchange.user.username} " \
                      f"на бирже {trade.exchange.name}: " \
                      f"монета комиссии трейда не совпадает с монетой комиссии сделки в целом (comission_open)"
                logger.warning(msg)
    elif trade.trade_type == Trade.ORDER_TYPE_CLOSE:
        # Сделка на закрытие (или уменьшение) позиции
        # 2. Рассчитываем суммы трейда с учетом комиссии
        trade_sum_clean, trade_volume_clean = calculate_clean_sum_trade_close(trade)
        # 3. Вносим изменения в сделку
        trade.deal.volume_close = round(trade.deal.volume_close + trade_volume_clean, settings.DIGITS_IN_COINS)
        trade.deal.comission_close = round(trade.deal.comission_close + trade.fee_value, settings.DIGITS_IN_COINS)
        if trade.deal.comission_close_coin is None and trade.fee_value > 0:
            trade.deal.comission_close_coin = trade.fee_coin
        elif trade.deal.comission_close_coin is not None and trade.fee_coin is not None:
            if trade.deal.comission_close_coin.id != trade.fee_coin.id:
                msg = f"{trade.deal}: Закрытие. Биржа {trade.exchange.name}. " \
                      f"Монета комиссии трейда не совпадает с монетой комиссии сделки в целом (comission_close)"
                logger.warning(msg)
        # Для сделки на закрытие рассчитываем PnL
        trade.deal.pnl = Decimal(round(trade.deal.pnl + trade.pnl, settings.DIGITS_IN_COINS))
        if trade.deal.volume < 0:
            msg = f"{trade.deal}: Закрытие. Биржа {trade.exchange.name}. Объем трейда ({trade.volume}) " \
                  f"больше остатка по сделке ({trade.deal.volume})"
            raise Exception(msg)
            # logger.info(msg)

        # 4. Вносим изменения в кошельки
        wt1, arr_to_save_1 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
                                                                            trade.deal.wallet_coin_base,
                                                                            -1 * trade_volume_clean,
                                                                            None,
                                                                            trade,
                                                                            trade.source,
                                                                            save_all_changed_objs=False)
        arr_to_save = arr_to_save + arr_to_save_1
        wt2, arr_to_save_2 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
                                                                            trade.deal.wallet_coin_quote,
                                                                            trade_sum_clean,
                                                                            None,
                                                                            trade,
                                                                            trade.source,
                                                                            save_all_changed_objs=False)
        arr_to_save = arr_to_save + arr_to_save_2

        # trade.deal.wallet_coin_base.balance = round(trade.deal.wallet_coin_base.balance - trade_volume_clean, settings.DIGITS_IN_COINS)
        # trade.deal.wallet_coin_quote.balance = round(trade.deal.wallet_coin_quote.balance + trade_sum_clean, settings.DIGITS_IN_COINS)
    else:
        raise Exception(f"Неизвестный тип ордера: {trade.trade_type}")

    # И напоследок проверяем, а не закрылась ли вообще сделка?
    quote_symbol = f"{trade.deal.coin_pair.coin_base.ticker}/{settings.MIN_POSITION_QUOTE_TICKER}"
    quote = get_quote(quote_symbol)
    if quote is not None and quote != 0:
        # Если котировку удалось получить - анализируем с дельтой по минимуму
        if round(trade.deal.volume * quote, settings.DIGITS_IN_COINS) < settings.MIN_POSITION_VOLUME:
            trade.deal.active = False
            # Устанавливаем для всей сделки дату закрытия
            trade.deal.time_close = trade.trade_time
        else:
            trade.deal.active = True
    else:
        # Если котировку получить не удалось - просто сравниваем с нулем
        if trade.deal.volume <= 0:
            trade.deal.active = False
            # Устанавливаем для всей сделки дату закрытия
            trade.deal.time_close = trade.trade_time
        else:
            trade.deal.active = True
    return arr_to_save


def load_from_trade_ccxt_spot(exchange: UserExchange, ccxt_trade) -> (Trade, []):
    """
    Формирование объекта Trade из данных, которые получены из библиотеки ccxt.
    :return: Кортеж (созданный/измененный объект Trade, массив всех созданных вспомогательных объектов
    (Coin, CoinPair, Deal, сам Trade)) для сохранения
    """
    datetime_local = datetime.strptime(ccxt_trade['datetime'], '%Y-%m-%dT%H:%M:%S.%fZ')
    return process_trade(exchange,
                         None,
                         ccxt_trade['symbol'],
                         ccxt_trade['id'],
                         datetime_local,
                         Decimal(ccxt_trade['amount']),
                         ccxt_trade['side'],
                         '',
                         Decimal(ccxt_trade['price']),
                         Decimal(ccxt_trade['fee']['cost']),
                         ccxt_trade['fee']['currency'],
                         Source.CCXT)


def load_from_trade_bybit_spot(exchange: UserExchange, bybit_trade, save_all=False) -> (Trade, []):
    """
    Формирование объекта Trade из данных, которые получены из библиотеки pybit.
    :param exchange: Биржа пользователя UserExchange
    :param bybit_trade: Трейд пользователя, полученный из библиотеки pybit
    :return: Кортеж (созданный/измененный объект Trade, массив всех созданных вспомогательных объектов для сохранения
    """
    # datetime_local = datetime.strptime(bybit_trade['datetime'], '%Y-%m-%dT%H:%M:%S.%fZ')
    # Формируем пару в формате BTC/USDT
    symbol = bybit_trade['symbol']
    commission_symbol = bybit_trade['feeTokenId']
    ix = symbol.find(commission_symbol)
    if ix != -1:
        if ix == 0:
            pair = commission_symbol + "/" + symbol[len(commission_symbol):]
        else:
            if ix == 0:
                # Валюта комиссии в начале пары (покупка)
                pair = symbol[0:len(commission_symbol)-1] + "/" + symbol[len(commission_symbol):]
            else:
                # Валюта комиссии вторая в паре (продажа)
                pair = symbol[0:ix] + "/" + commission_symbol
    else:
        # Странная ситуация, отсекаем 4 символа справа по-умолчанию
        pair = symbol[0:len(symbol)-4] + "/" + symbol[len(symbol)-4:]

    return process_trade(exchange,
                         None,
                         pair,
                         bybit_trade['tradeId'],            # [len(bybit_trade['orderId'])-8:],
                         datetime.utcfromtimestamp(int(bybit_trade['executionTime'])/1000),
                         Decimal(bybit_trade['orderQty']),
                         'buy' if bybit_trade['isBuyer'] == '0' else 'sell',
                         '',
                         Decimal(bybit_trade['orderPrice']),
                         Decimal(bybit_trade['execFee']),
                         commission_symbol,
                         Source.PYBIT,
                         True,
                         save_all)


def sort_trades_dictionary(trades: [], sort_field: str) -> []:
    return sorted(trades, key=lambda t: t[sort_field])
    # unsorted_dict = {}
    # for trade in trades:
    #     unsorted_dict[trade[sort_field]] = trade
    # sorted_dict = sorted(unsorted_dict.items(), key=lambda x: x[0])
    # sorted_trades = []
    # for sorder_tulpe in sorted_dict:
    #     sorted_trades.append(sorder_tulpe[1])
    # return sorted_trades


def delete_trade(trade: int | Trade) -> None:
    """
    Корректирует вычислимые параметры сделки, к которой привязан данный трейд
    :param trade: трейд, который удаляется из сделки: id или объект.
    """
    if type(trade) == int:
        trade = Trade.objects.select_related('deal', 'deal__coin_pair', 'deal__coin_pair__coin_base',
                                             'deal__coin_pair__coin_quote', 'exchange').get(id=trade)
    else:
        # Необходимо быть 100% уверенными, что параметры сделки свежие, только что из базы
        # Иначе можно получить ситуацию, что сделка уже изменена, а мы пересчитываем математику
        # исходя из старых значений
        trade.deal.refresh_from_db()

    deal = trade.deal

    # 1. Текущая сумма всей сделки в котируемой валюте по накопленному курсу сделки
    deal_sum = round(deal.volume * deal.rate_open, settings.DIGITS_IN_COINS)

    # wallet_objects_to_save = []
    if trade.trade_type == Trade.ORDER_TYPE_OPEN:
        # Удаляем сделку на открытие (или увеличение) позиции
        # Показатели рассчитываем так же, как и при отерытии
        trade_sum_clean, trade_volume_clean = calculate_clean_sum_trade_open(trade)
        # 3. Вносим изменения в сделку
        deal.volume_open = round(deal.volume_open - trade_volume_clean, settings.DIGITS_IN_COINS)
        deal.comission_open = round(deal.comission_open - trade.fee_value, settings.DIGITS_IN_COINS)
        # Перерасчитываем курс
        if deal.volume != 0:
            deal.rate_open = round(Decimal((deal_sum - trade_sum_clean) / deal.volume), settings.DIGITS_IN_COINS)
        # # 4. Вносим изменения в кошельки
        # wt1, arr_to_save_1 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
        #                                                                     trade.deal.wallet_coin_base,
        #                                                                     -1 * trade_volume_clean,
        #                                                                     None,
        #                                                                     trade,
        #                                                                     save_all_changed_objs=False)
        # wallet_objects_to_save += arr_to_save_1
        # wt2, arr_to_save_2 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
        #                                                                     trade.deal.wallet_coin_quote,
        #                                                                     trade_sum_clean,
        #                                                                     None,
        #                                                                     trade,
        #                                                                     save_all_changed_objs=False)
        # wallet_objects_to_save += arr_to_save_2
        # arr_to_save = arr_to_save + arr_to_save_2
        # deal.wallet_coin_base.balance = round(deal.wallet_coin_base.balance - trade_volume_clean, settings.DIGITS_IN_COINS)
        # deal.wallet_coin_quote.balance = round(deal.wallet_coin_quote.balance + trade_sum_clean, settings.DIGITS_IN_COINS)
    elif trade.trade_type == Trade.ORDER_TYPE_CLOSE:
        # Удаляется сделка на закрытие (или уменьшение) позиции
        # Показатели рассчитываем так же, как и при отерытии
        trade_sum_clean, trade_volume_clean = calculate_clean_sum_trade_close(trade)
        deal.volume_close = round(deal.volume_close - trade_volume_clean, settings.DIGITS_IN_COINS)
        deal.comission_close = round(deal.comission_close - trade.fee_value, settings.DIGITS_IN_COINS)
        # Корректируем PnL
        deal.pnl = Decimal(round(deal.pnl - trade.pnl, settings.DIGITS_IN_COINS))
        # 4. Вносим изменения в кошельки
        # wt1, arr_to_save_1 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
        #                                                                     trade.deal.wallet_coin_base,
        #                                                                     trade_volume_clean,
        #                                                                     None,
        #                                                                     trade,
        #                                                                     save_all_changed_objs=False)
        # wallet_objects_to_save += arr_to_save_1
        # # arr_to_save = arr_to_save + arr_to_save_1
        # wt2, arr_to_save_2 = WalletTransaction.process_transaction_from_raw(trade.exchange.user,
        #                                                                     trade.deal.wallet_coin_quote,
        #                                                                     -1 * trade_sum_clean,
        #                                                                     None,
        #                                                                     trade,
        #                                                                     save_all_changed_objs=False)
        # wallet_objects_to_save += arr_to_save_2
        # arr_to_save = arr_to_save + arr_to_save_2
        # deal.wallet_coin_base.balance = round(deal.wallet_coin_base.balance + trade_volume_clean, settings.DIGITS_IN_COINS)
        # deal.wallet_coin_quote.balance = round(deal.wallet_coin_quote.balance - trade_sum_clean, settings.DIGITS_IN_COINS)
    else:
        raise Exception(f"Неизвестный тип ордера: {trade.trade_type}")

    # 4. Получаем список транзакций по кошелькам для данного трейда для последующего отката
    wt_transactions = WalletTransaction.objects.filter(trade_id=trade.id)

    # И напоследок проверяем, а не закрылась ли вообще сделка?
    quote_symbol = f"{deal.coin_pair.coin_base.ticker}/{settings.MIN_POSITION_QUOTE_TICKER}"
    quote = get_quote(quote_symbol)
    if quote is not None and quote != 0:
        # Если котировку удалось получить - анализируем с дельтой по минимуму
        if deal.volume * quote < settings.MIN_POSITION_VOLUME:
            deal.active = False
        else:
            deal.active = True
    else:
        # Если котировку получить не удалось - просто сравниваем с нулем
        if deal.volume <= 0:
            deal.active = False
        else:
            deal.active = True

    # Сохраняем сделанные изменения. Сделка удаляется если она полностью закрылась
    with transaction.atomic():
        for obj in wt_transactions:
            obj.rollback()
            # if obj.wallet.balance < 0
        trade.delete()
        if deal.active is False:
            deal.delete()
        else:
            deal.save()


def calculate_clean_sum_trade_close(trade):
    logger.debug("trade_logic.calculate_clean_sum_trade_close")

    if trade.fee_value > 0 and trade.fee_coin is not None:
        if trade.fee_coin.ticker == trade.deal.coin_pair.coin_quote.ticker:
            # Если комиссия за закрытие/продажу списывается в котируемой валюте, значит что сначала
            # произойдет конвертация, а потом уже из итога спишется комиссия. Это повлияет на PnL
            # Для ордера на закрытие рассчитываем его PnL с учетом уплаченной комиссии в котируемой валюте
            # Продаем всю сумму
            trade_volume_clean = trade.volume
            # А получаем за минусом комиссии в котируемой валюте
            trade_sum_clean = trade.volume * trade.rate - trade.fee_value
            trade.pnl = Decimal((trade.rate - trade.deal.rate_open) * trade_volume_clean) - trade.fee_value
        elif trade.fee_coin.ticker == trade.deal.coin_pair.coin_base.ticker:
            # Продаем всю сумму
            trade_volume_clean = trade.volume
            # А получаем за минусом комиссии в базовой валюте
            trade_sum_clean = (trade.volume - trade.fee_value) * trade.rate
            trade.pnl = Decimal((trade.rate - trade.deal.rate_open) * (trade_volume_clean - trade.fee_value))
        else:
            # Комиссия списалась в какой-то другой валюте, поэтому здесь комиссию не учитываем.
            trade_volume_clean = trade.volume
            trade_sum_clean = trade.volume * trade.rate
            trade.pnl = Decimal((trade.rate - trade.deal.rate_open) * trade_volume_clean)
            msg = f"По сделке с типом {trade.trade_type} пользователя {trade.exchange.user.username} " \
                  f"монета комиссии отличается от базовой. Биржа спишет эту сумму с кошелька {trade.fee_coin.ticker}."
            logger.info(msg)
    else:
        trade_volume_clean = trade.volume
        trade_sum_clean = trade_volume_clean * trade.rate
        trade.pnl = Decimal((trade.rate - trade.deal.rate_open) * trade_volume_clean)
    return trade_sum_clean, trade_volume_clean


def calculate_clean_sum_trade_open(trade):
    logger.debug("trade_logic.calculate_clean_sum_trade_open")
    if trade.fee_value > 0 and trade.fee_coin is not None:
        if trade.fee_coin.ticker == trade.deal.coin_pair.coin_base.ticker:
            # Если комиссия за покупку списывается в базовой валюте - необходимо уменьшить на эту сумму размер позиции
            trade_volume_clean = trade.volume - trade.fee_value
            # При этом сумму списания оставляем неизменной, т.е. комиссия ухудшает курс
            trade_sum_clean = trade.volume * trade.rate  # trade_volume_clean
            # trade.deal.volume_open -= trade.fee_value
        elif trade.fee_coin.ticker == trade.deal.coin_pair.coin_quote.ticker:
            # Если комиссия за покупку списывается в котируемой валюте - объем сделки не трогаем
            trade_volume_clean = trade.volume
            # А сумму комиссии добавляем к общей сумме трейда в котируемой валюте, т.е. комиссия ухудшает курс
            trade_sum_clean = trade_volume_clean * trade.rate + trade.fee_value
        else:
            # Комиссия списалась в какой-то другой валюте, поэтому здесь комиссию не учитываем.
            trade_volume_clean = trade.volume
            trade_sum_clean = trade_volume_clean * trade.rate
            msg = f"По сделке с типом {trade.trade_type} пользователя {trade.exchange.user.username} " \
                  f"монета комиссии отличается от базовой. Биржа спишет эту сумму с кошелька {trade.fee_coin.ticker}."
            logger.info(msg)
    else:
        trade_volume_clean = trade.volume
        trade_sum_clean = trade_volume_clean * trade.rate
    return trade_sum_clean, trade_volume_clean


def delete_whole_deal(deal_id: int):
    logger.debug("trade_logic.delete_whole_deal")
    deal = Deal.objects.select_related('coin_pair',
                                       'coin_pair__coin_base',
                                       'portfolio').get(id=deal_id)
    trades = Trade.objects.filter(deal_id=deal_id)
    # Транзакции по кошелькам формируем в порядке убывания даты - от последних к первым,
    # чтобы откат происходил корректно.
    wallet_transactions = WalletTransaction.objects.filter(trade__deal=deal).order_by('-transaction_time').all()

    with transaction.atomic():
        if wallet_transactions is not None:
            for tr in wallet_transactions:
                tr.rollback()
        # Удаляем все трейды
        for trade in trades:
            trade.delete()
        # Удаляем запись о сделке
        deal.delete()


def move_whole_deal(deal_id: int, dst_portfolio_id: int):
    logger.debug("trade_logic.move_whole_deal")
    deal_src = Deal.objects.get(id=deal_id)
    coin_pair_id = deal_src.coin_pair_id
    # Проверяем, если в новом портфеле уже есть такая пара
    deal_dst = Deal.objects.filter(coin_pair_id=coin_pair_id, portfolio_id=dst_portfolio_id).first()
    if deal_dst is not None:
        # Если в целевом портфеле такая сделка уже есть - пробуем перебросить все трейды по очереди,
        # если позволит проверка по времени: если все существующие трейды в deal_dst были сделаны раньше первого
        # трейда в deal_src - можно последовательно перебрасывать все трейды, иначе - нельзя.
        last_dst_trade: Trade = Trade.objects.filter(deal_id=deal_dst.id).order_by('-trade_time').first()
        src_trades = Trade.objects.select_related('deal', 'deal__coin_pair', 'deal__coin_pair__coin_base',
                                                  'deal__coin_pair__coin_quote', 'exchange')\
                                  .filter(deal_id=deal_src.id).order_by('trade_time')
        first_src_trade: Trade = src_trades.first()
        if first_src_trade.trade_time >= last_dst_trade.trade_time:
            # Первый трейд в deal_src позже, чем последний в deal_dst - можно последовательно перегонять все трейды
            dst_portfolio = UserPortfolio.objects.get(id=dst_portfolio_id)
            # -------------------------------------------------------------------------------------------
            # ОБЩАЯ ТРАНЗАКЦИЯ ПО СОЗДАНИЮ НОВЫХ И УДАЛЕНИЮ СТАРЫХ ТРЕЙДОВ
            with transaction.atomic():
                objs_to_delete = []
                for src_trade in src_trades:
                    fee_coin_ticker = src_trade.fee_coin.ticker if src_trade.fee_coin is not None else ""
                    # Не ждем - сразу пишем в БД, по-идее все внутри общей транзакции, если ошибка - все откатится
                    process_trade(src_trade.exchange, dst_portfolio,
                                  src_trade.deal.coin_pair.symbol,
                                  src_trade.trade_id, src_trade.trade_time, src_trade.volume,
                                  src_trade.trade_dir, src_trade.trade_type,
                                  src_trade.rate, src_trade.fee_value, fee_coin_ticker,
                                  src_trade.source,
                                  False, True)
                    objs_to_delete.append(src_trade)
                # Удаление трейдов должно осуществляться в обратной последовательности,
                # чтобы корректно сработала вся математика
                for i in range(len(objs_to_delete) - 1, -1, -1):
                    trade_to_del = objs_to_delete[i]
                    delete_trade(trade_to_del.id)
            # -------------------------------------------------------------------------------------------
        else:
            coin_pair = CoinPair.objects.select_related('coin_base', 'coin_quote').get(id=coin_pair_id)
            port_old = UserPortfolio.objects.get(id=deal_src.portfolio_id)
            port_new = UserPortfolio.objects.get(id=dst_portfolio_id)
            msg = f"Перенос сделки целиком из портфеля {port_old.name} в {port_new.name} невозможен, поскольку в портфеле " \
                  f"{port_new.name} уже есть сделка {coin_pair.symbol}"
            raise Exception(msg)
    else:
        # Если в целевом портфеле такой сделки нет - просто меняем у сделки portfolio_id
        deal_src.portfolio_id = dst_portfolio_id
        deal_src.save()


def move_last_deal_trade(deal_id: int, new_portfolio_id: int) -> Trade | None:
    """
    Перенос наиболее позднего трейда из сделки deal_id в портфель new_portfolio_id
    :param deal_id: id сделки, из которой переносится трейд
    :param new_portfolio_id: id портфеля, в который переносится трейд
    :return: Новый трейд, который создан в портфеле new_portfolio_id или None, если у сделки трейдов не обнаружено
    """
    # получаем последний трейд по данной сделке

    old_trade = Trade.objects.select_related('deal', 'deal__coin_pair', 'deal__coin_pair__coin_base',
                                             'deal__coin_pair__coin_quote', 'exchange')\
                             .filter(deal_id=deal_id).order_by('-trade_time').first()
    if old_trade is None:
        return None

    portfolio = UserPortfolio.objects.get(id=new_portfolio_id)
    # Создаем новый трейд в другом портфеле, но пока не записываем - все будет в одной транзакции с удалением
    fee_coin_ticker = old_trade.fee_coin.ticker if old_trade.fee_coin is not None else ""
    with transaction.atomic():
        new_trade, arr_to_save = process_trade(old_trade.exchange, portfolio, old_trade.deal.coin_pair.symbol,
                                               old_trade.trade_id, old_trade.trade_time, old_trade.volume,
                                               old_trade.trade_dir, old_trade.trade_type,
                                               old_trade.rate, old_trade.fee_value, fee_coin_ticker, old_trade.source,
                                               False, True)

        if new_trade is not None and new_trade.volume > 0:
            delete_trade(old_trade)
            return new_trade
        else:
            raise Exception("Перенос трейда между портфелями: не удалось пересохранить трейд в новый портфель!")


class SaveTradeResult:
    def __init__(self):
        self.success: bool = True
        self.error_message = ""
        self.new_pairs_count = 0
        self.saved_objects = []


def save_trade(arr_to_save: [], inform_redis_new_pair_if_found=True) -> SaveTradeResult:
    # TODO: разобраться с последовательнтстью записи объектов
    save_result = SaveTradeResult()
    if len(arr_to_save) > 0:
        ordered_list = reorder_trade_objects(arr_to_save)

        with transaction.atomic():
            for obj in ordered_list:
                if obj not in save_result.saved_objects:
                    obj.save()
                    save_result.saved_objects.append(obj)
                    if type(obj) is CoinPair:   # .__class__.__name__ == "CoinPair":
                        logger.debug(f"Сохранена новая валютная пара {obj.symbol}")
                        save_result.new_pairs_count += 1
    if inform_redis_new_pair_if_found and save_result.new_pairs_count > 0:
        redis_server.set_new_pair_flag(True)
        logger.info(f"В ходе загрузки были сформированы новые валютные пары в количестве {save_result.new_pairs_count} единиц. "
                    f"Выдан сигнал в redis server.")
    return save_result


def reorder_trade_objects(arr_to_save: []) -> []:
    """
    Метод предназначен для упорядочивания объектов для записи в соответствии с правилами ссылочной целоснтности
    :param arr_to_save: список объектов, подлежащих сохранению
    :return: список объектов в порядке, который позволит их сохранить без ошибок ссылочной целостности
    """
    type_order = [Coin, CoinPair, UserWallet, Deal, Trade, WalletTransaction]
    ordered_list = []
    # Сортируем объекты для записи в соответствии со ссылочной целостностью
    for t_type in type_order:
        for obj in arr_to_save:
            if type(obj) is t_type:
                ordered_list.append(obj)
    # Если вдруг в списке есть объекты, не учтенные в перечне типов - выбрасываем Exception
    for obj in arr_to_save:
        tt = type(obj)
        if tt not in type_order:
            msg_err = f"save_order: в списке типов отсутствует {tt}! " \
                      f"Необходимо разобраться и скорректировать список!"
            raise Exception(msg_err)

    return ordered_list



#
#                 timestamp = _helpers.generate_timestamp()
#                 signature = self._auth(
#                     payload=req_params,
#                     recv_window=recv_window,
#                     timestamp=timestamp,
#                 )
#                 headers = {
#                     "Content-Type": "application/json",
#                     "X-BAPI-API-KEY": self.api_key,
#                     "X-BAPI-SIGN": signature,
#                     "X-BAPI-SIGN-TYPE": "2",
#                     "X-BAPI-TIMESTAMP": str(timestamp),
#                     "X-BAPI-RECV-WINDOW": str(recv_window),
#                 }
#
#     import time
#
#     def generate_timestamp():
#         """
#         Return a millisecond integer timestamp.
#         """
#         return int(time.time() * 10**3)
#
#     def _auth(self, payload, recv_window, timestamp):
#         """
#         Generates authentication signature per Bybit API specifications.
#         """
#
#         api_key = self.api_key
#         api_secret = self.api_secret
#
#         if api_key is None or api_secret is None:
#             raise PermissionError("Authenticated endpoints require keys.")
#
#         param_str = str(timestamp) + api_key + str(recv_window) + payload
#         hash = hmac.new(
#             bytes(api_secret, "utf-8"),
#             param_str.encode("utf-8"),
#             hashlib.sha256,
#         )
#         return hash.hexdigest()
#
#