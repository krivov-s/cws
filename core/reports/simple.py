from django.conf import settings
from django.db.models import Sum  # , F
from core.models import Deal
from core.models import Trade
from core.models import CoinPair
from core.models import UserWallet, UserExchange, UserPortfolio
from tgbot.models import TelegramUser
from datetime import datetime
# import core.common.constants as constants
# from core.models import Coin
# from core.models import CoinPair
# from core.models import Deal
# from core.models import Trade
# from core.models import UserExchange

import logging
logger = logging.getLogger(__name__)


# region 1. Отчеты по открытым позициям
def get_all_open_positions(tg_user_id: str) -> []:
    tg_user = TelegramUser.get_telegram_user(tg_user_id)
    deals = Deal.objects.filter(portfolio__user_id=tg_user.user_id, active=True).order_by('portfolio_id')
    if len(deals) == 0:
        return [f"Открытые позиции отсутствуют"]
    else:
        return _gen_report_open_positions_short(deals)


def get_pair_open_positions(pair: str, tg_user_id: str, trades_in_history: int = 5) -> []:
    """
    Формирование мини-отчета об открытых позициях пользователя по конкретной паре
    :param pair: Торговая пара, для которой нужно построить отчет
    :param tg_user_id: id пользователя в телеграм (строка)
    :param trades_in_history: ограничение по количеству сделок, которые включать в отчет. Если == 0 - все сделки
    :return: массив, каждый элемент массива - отчет по открытой позиции (строка, могут быть позиции на разных биржах)
    """
    tg_user = TelegramUser.get_telegram_user(tg_user_id)
    coin_pair = CoinPair.get_coin_pair(pair)
    deals = Deal.objects.filter(portfolio__user_id=tg_user.user_id, active=True, coin_pair=coin_pair)
    if len(deals) == 0:
        return [f"Открытые позиции по торговой паре {pair} отсутствуют"]
    else:
        return _gen_report_open_positions_details(deals, trades_in_history)


def get_coin_open_positions(ticker: str, tg_user_id: str, trades_in_history: int = 10) -> []:
    """
    Формирование мини-отчета об открытых позициях пользователя по монете (в любой комбинации где она базовая)
    :param ticker: Монета, для которой нужно построить отчет (базовая монета в торговой паре)
    :param tg_user_id: id пользователя в телеграм (строка)
    :param trades_in_history: ограничение по количеству сделок, которые включать в отчет. Если == 0 - все сделки
    :return: массив, каждый элемент массива - отчет по открытой позиции (строка)
    """
    tg_user = TelegramUser.get_telegram_user(tg_user_id)

    deals = Deal.objects.filter(user_id=tg_user.user_id, active=True, coin_pair__coin_base__ticker=ticker)
    if len(deals) == 0:
        return [f"Открытые позиции по монете {ticker} отсутствуют"]
    else:
        return _gen_report_open_positions_details(deals, trades_in_history)


def get_open_positions_coin_for_tg_user(tg_user_id: str) -> []:
    """
    Список тикеров монет, по которым у пользователя есть открытые позиции
    :param tg_user_id: id пользователя в телеграм (строка)
    :return: массив, каждый элемент массива - тикет монеты
    """
    report = []
    tg_user = TelegramUser.get_telegram_user(tg_user_id)
    deals = Deal.objects.filter(portfolio__user_id=tg_user.user_id, active=True)\
                        .order_by("coin_pair__coin_base__ticker", "coin_pair__coin_quote__ticker")
    for deal in deals:
        if deal.coin_pair.symbol not in report:
            if (deal.sum_current > settings.MIN_POSITION_VOLUME
                    or deal.coin_pair.coin_quote.ticker != settings.TICKER_USD):
                report.append(deal.coin_pair.symbol)

    return report
# endregion


# region 2. Отчеты по PnL
def get_pnl_coin(portfolio_id: str, coin: str, date_1: datetime, date_2: datetime, user_id: int) -> str:
    """
    Формирование краткого отчета по прибылям/убыткам по заданной базовой монете (к любой котируемой)
    или по всем монетам сразу (списком)
    :param portfolio_id: если задан - по всем монетам заданного портфеля
    :param coin: тикет монеты, если = * то отчет по всем монетам
    :param date_1: дата начала периода, если не задано или datetime.min - берем за весь период до date_2
    :param date_2: дата окончания периода, если не задано или datetime.min - берем за период с date_1 и по текущий день
    :param user_id: идентификатор пользователя в системе (django_user)
    :return:
    """
    mini_report = ""
    # tg_user = TelegramUser.get_telegram_user(tg_user_id)
    queryset = Trade.query_trades(user_id, portfolio_id, coin, date_1, date_2)
    queryset = queryset.values('deal__coin_pair')
    pnls = queryset.order_by('deal__coin_pair').annotate(total_pnl=(Sum('pnl')))

    if len(pnls) == 0:
        mini_report = "Сведения отсутствуют"
    else:
        total = 0
        for pnl in pnls:
            pair = CoinPair.objects.get(id=pnl['deal__coin_pair'])
            pnl = round(float(pnl['total_pnl']), settings.DIGITS_IN_COINS)
            total += pnl
            mini_report += f"{pair.symbol} = {pnl:n}{pair.coin_quote.short_ticket}\n"
        if len(pnls) > 1:
            mini_report += "-----------------------\n"
            mini_report += f"ВСЕГО: {total:n}"

    return mini_report
# endregion


# region 3. Отчеты по депозиту
def get_all_wallets(user_id: str) -> str:
    # Сортировку выполняем средствами питона, посокльку поле balance - вычислимое
    wallets = UserWallet.objects.select_related('coin').filter(user_id=user_id).order_by('coin__ticker').all()
    # wallets = sorted(wallets, key=lambda wallet: wallet.balance)

    if len(wallets) == 0:
        return f"Кошельки отсутствуют"
    else:
        report = "<b>Список кошельков\n</b>"
        for wallet in wallets:
            bal = round(float(wallet.balance), settings.DIGITS_IN_COINS)
            if bal != 0:
                report += f"{wallet.coin.ticker} = {bal:n}\n"
        return report
# endregion


# region 4. Отчеты по конфигурации
def report_config(tg_user_id: int) -> str:
    rep = ""
    res, user_or_error = TelegramUser.find_django_user(tg_user_id)
    if res is True:
        rep = rep + f"Системное имя: {user_or_error.username}\n"
    else:
        raise Exception(user_or_error)

    user_id = TelegramUser.get_django_user(tg_user_id)
    exchanges = UserExchange.objects.select_related('default_portfolio').filter(user_id=user_id)
    portfolios = UserPortfolio.objects.filter(user_id=user_id)

    exch_str = ""
    for exch in exchanges:
        exch_str = exch_str + f" - {exch.name}\n     <i>портфель: {exch.default_portfolio.name}</i>\n"
        if exch.is_active is True:
            exch_str = exch_str + "     <i>опрос сделок активен</i>\n"
        else:
            exch_str = exch_str + "     <i>опрос сделок не активен</i>\n"

    port_str = ""
    for port in portfolios:
        port_str = port_str + f" - {port.name}\n"

    if len(exch_str) == 0:
        rep += f"Биржевых ключей не зарегистрировано\n"
    else:
        rep += f"<b>Биржи:</b>\n" + exch_str

    if len(port_str) == 0:
        rep += f"Портфелей не зарегистрировано\n"
    else:
        rep += f"<b>Портфели:</b>\n" + port_str

    return rep

# endregoin


# region Внутренние служебные методы
def _gen_report_open_positions_details(deals, trades_in_history) -> []:
    report = []
    for deal in deals:
        pnl = deal.pnl_current
        msg = f"-------OPEN-POSITION--------\n"
        msg += f"id: {deal.id}\n" \
               f"Портфель: <b>{deal.portfolio.name}</b>\n" \
               f"Пара: <b>{deal.coin_pair.symbol}</b> \n" \
               f"Объем: <b>{float(round(deal.volume, settings.DIGITS_IN_COINS)):n}</b>\n" \
               f"Сумма закупки: <b>{float(round(deal.rate_open * deal.volume, settings.DIGITS_IN_COINS)):n}</b>\n" \
               f"Цена открытия: <b>{float(round(deal.rate_open, settings.DIGITS_IN_COINS)):n}</b>\n" \
               f"Текущая цена: <b>{float(round(pnl.quote, settings.DIGITS_IN_COINS)):n}</b>\n" \
               f"Текущая сумма: <b>{float(round(deal.sum_current, settings.DIGITS_IN_COINS)):n}</b>\n" \
               f"Текущий PnL: <b>{float(round(pnl.pnl_val, settings.DIGITS_IN_COINS)):n} ({float(round(pnl.pnl_prc, settings.DIGITS_IN_PRC)):+n}%)</b>\n" \
               f"Фикс. PnL: <b>{float(round(deal.pnl, settings.DIGITS_IN_COINS)):n}</b>\n"
        if deal.comment is not None and deal.comment != "":
            msg += f"Примечание: <b>{deal.comment}</b>\n"
        msg += f"-------trades--------\n"
        trades = Trade.objects.filter(deal_id=deal.id).order_by("-trade_time")
        ix = 0
        for trade in trades:
            trade_time = trade.trade_time.strftime('%Y-%m-%d %H:%S')
            if trade.trade_dir == Trade.ORDER_DIR_BUY:
                sign = "+"
            else:
                sign = "-"
            trade_volume = f"<b>{sign}</b>{float(round(trade.volume, settings.DIGITS_IN_COINS)):g}"
            trade_price = f"{float(round(trade.rate, settings.DIGITS_IN_COINS)):g}"
            trade_sum = f"{float(round(trade.volume * trade.rate, settings.DIGITS_IN_COINS)):g}"
            if trade.pnl != 0:
                trade_pnl = f"pnl={float(round(trade.pnl, settings.DIGITS_IN_COINS)):g}"
            else:
                trade_pnl = ""
            msg += f"{trade_time} {trade_volume}*{trade_price}={trade_sum} {trade_pnl}\n"
            ix += 1
            if trades_in_history != 0 and ix >= trades_in_history:
                msg += f"...\n"
                break
        msg += f"-------OPEN-POSITION--------"
        report.append(msg)
        logger.debug(msg)
    return report


def _gen_report_open_positions_short(deals) -> []:
    reports = []
    report = ""
    portfolio_name = ""
    for deal in deals:
        # Если перешли к другой бирже - делаем новое сообщение
        if portfolio_name != deal.portfolio.name:
            portfolio_name = deal.portfolio.name
            if len(report) > 0:
                reports.append(report)
            report = f"<b><u>{portfolio_name}</u></b>"
        if len(report) > 0:
            report += "\n"
        pnl = deal.pnl_current
        pnl.pnl_val = round(pnl.pnl_val, settings.DIGITS_IN_COINS)
        pnl.pnl_prc = round(pnl.pnl_prc, settings.DIGITS_IN_PRC)
        pnl.quote = round(pnl.quote, settings.DIGITS_IN_COINS)
        ticket_quote = deal.coin_pair.coin_quote.name.upper()
        quote_symb = "$" if ticket_quote == settings.TICKER_USD else ticket_quote
        current_sum = round(pnl.quote * deal.volume, settings.DIGITS_IN_COINS)
        report += f"<b>{deal.coin_pair.symbol}</b>\n" \
                  f"  {current_sum}{quote_symb} => {pnl.pnl_prc:+n}%/{pnl.pnl_val}{quote_symb}"
    if len(report) > 0:
        reports.append(report)
    return reports
# endregion


"""
def report_orders(message ,period ,coin=""):
    filepath = ""
    filedata = None
    try:
        filepath = reports.orders(period ,coin)
        if filepath != "":
            filedata = open(filepath, 'rb')
            bot.send_document(message.chat.id, filedata)
        else:
            bot_send_message(message.chat_id, "Отчет не сформирован")
    except BaseException as e:
        logger.error(e)
        bot_send_message(message.chat_id, "Ошибка при формировании отчета")
    finally:
        if not filedata is None:
            filedata.close()
        if filepath != "":
            os.remove(filepath)

# ================================================================
# Формирование и отправка отчета по портфелю
# ================================================================
def report_portfolio(message):
    filepath = ""
    filedata = None
    try:
        file_name = f"portfolio_{message.chat.id}.xlsx"
        path_to_report = os.path.join(tempfile.mkdtemp() ,file_name)

        filepath = reports.portfolio(path_to_report=path_to_report)
        i f(filepath != ""):
            filedata = open(filepath, 'rb')
            bot.send_document(message.chat.id, filedata)
        else:
            bot_send_message(message.chat_id, "Отчет не сформирован")
    except BaseException as e:
        logger.error(e)
        bot_send_message(message.chat.id, "Ошибка при формировании отчета")
    finally:
        if not filedata is None:
            filedata.close()
        if filepath != "":
            os.remove(filepath)

def answer_all_open_positions(message):
    logger.info \
        (f"Получен запрос на все открытые позиции. chat_id = {message.chat.id}. username = {message.chat.username}.")
    try:
        # Формируем фрейм со списком открытых позиций со всеми рассчитанными данными
        df = helpers.build_frame_open_positions()

        # markup = telebot.types.InlineKeyboardMarkup()
        # markup.add(telebot.types.InlineKeyboardButton(text='Тест1', callback_data="Тест1"))
        # markup.add(telebot.types.InlineKeyboardButton(text='Тест2', callback_data="Тест2"))

        if not df is None:
            df = df.sort_values(by=['exchange' ,'current_val'], ascending=[True ,False])
            str_message = ""
            str_exch = ""
            for id, row in df.iterrows():
                # id - это индекс фрейма, в нашем случае - значение столбца id
                i f(row['current_val'] > params.min_volume):
                    # Возвращаем только позиции, текущая стоимость которых больше 10 центов
                    i f(row['exchange'] != str_exch):
                        str_message += f"*{row['exchange']}*\n"
                        str_exch = row['exchange']
                    str_message += f"{row['coin']} {round(row['deal_volume'] ,5)}={round(row['current_val'] ,2)}$ => [{round(row['current_pnl_prc'] ,2)}%/{round(row['current_pnl'] ,2)}$]\n"
            bot_send_message(message.chat.id, text=str_message, parse_mode="Markdown")  # , reply_markup=markup)
        else:
            logger.info("Процедура формирования фрейма вернула пустой фрейм.")
            bot_send_message(message.chat.id, text="Открытые позиции не найдены.")  # , reply_markup=markup, parse_mode="Markdown")
    except BaseException as e:
        logger.error(e)
        bot_send_message(message.chat.id, text="Ошибка при обработке запроса")  # , reply_markup=markup, parse_mode="Markdown")


def answer_coin_open_positions_orders(coin, message):
    logger.info \
        (f"Получен запрос на список сделок по монете {coin}. chat_id = {message.chat.id}. username = {message.chat.username}.")
    conn = db_lib.get_connection()
    # Список активных сделок по монете
    try:
        df = helpers.read_coin_orders_from_db_as_frame(coin, conn)
        if not df is None:
            df = df.sort_values(by=['exchange' ,'order_time'], ascending=[True ,True])
            str_message = ""
            str_exch = ""
            for id, row in df.iterrows():
                # id - это индекс фрейма, в нашем случае - значение столбца id
                i f(row['exchange'] != str_exch):
                    i f(len(str_exch) > 0):
                        # Для каждой биржи (если их несколько) отправляется свое сообщение
                        bot_send_message(message.chat.id, str_message)
                    str_message = f"*{row['exchange']}*\n"
                    str_exch = row['exchange']
                str_message += f"{row['order_time']} "
                if (row['order_dir'] == 'buy'):
                    str_message += f"+{round(row['coin_base_value'] ,5)} at {round(row['rate'] ,5)}\n"
                else:
                    str_message += f"-{round(row['coin_base_value'] ,5)} at {round(row['rate'] ,5)} pnl={round(row['PnL'] ,3)}\n"
            # А здесь для последней биржи или для единственной :)
            bot_send_message(message.chat.id, str_message)
        else:
            logger.info("Процедура формирования фрейма вернула пустой фрейм.")
            bot_send_message(message.chat.id, text="Открытые позиции не найдены.")  # , reply_markup=markup, parse_mode="Markdown")
    except BaseException as e:
        logger.error(e)
        bot_send_message(message.chat.id, text="Ошибка при обработке запроса")  # , reply_markup=markup, parse_mode="Markdown")

'''
            if(message.text.count('.') == 1): 
                # /. или /.coin
                else:
                    # Открытые позиции по конкретной монете
                    coin = message.text[2:].upper()
                    if(len(coin) > 0):
                        conn = db_lib.get_connection()
                        deals = helpers.read_coin_deals_from_db(coin, conn)
                        if (deals is None or len(deals) == 0):
                            bot_send_message(message.chat.id, text=f"*Открытые позиции по {coin} отсутствуют*")
                        else:
                            for deal in deals:
                                deal_params = db_lib.get_deal_params(deal[0], conn)
                                str_positions = bot_msg_builder.build_open_positions(coin, deal[4], deal_params)
                                bot_send_message(message.chat.id, text=f"*=======OPEN-POSITION========*\n {str_positions} *=======OPEN-POSITION========*\n", parse_mode="Markdown")
                    return True
            elif(message.text.count('.') == 3): 
                # /..coin.w или ..coin.m
                pass
'''
# ==========================================================================
# Запрос на инфо по лимитным ордерам в формате /lo
# ==========================================================================
def answer_limit_orders(message):
    logger.info(f"Получен запрос на лимитные ордера. chat_id = {message.chat.id}. username = {message.chat.username}.")
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("Binance")
    btn2 = types.KeyboardButton("Bybit")
    btn3 = types.KeyboardButton("Okx")
    btn4 = types.KeyboardButton("Везде")
    back = types.KeyboardButton("Вернуться в главное меню")
    markup.add(btn1, btn2, btn3, btn4, back)
    bot_send_message(message.chat.id, text="Где смотрим?")  # , reply_markup=markup)

# ==========================================================================
# Запрос на инфо по прибылям/убыткам за предопределенный интервал/период
# ==========================================================================
def answer_pnl(message, period, coin = ""):
    coin_text = coin if coin != "" else "все"
    logger.info \
        (f"Получен запрос PnL. Период = '{period}'. Монета - {coin_text}. chat_id = {message.chat.id}. username = {message.chat.username}.")
    pnl = reports.pnl_total(period, coin)
    msg = f"PnL {helpers.period_to_text(period)} : ${round(pnl ,2)}"
    if coin != "":
        msg = coin.upper() + " " + msg

    bot_send_message(message.chat.id, text = msg)
"""