# import websocket
# import keyboard
from enum import Enum

import locale

import locales.vocabulary

locale.setlocale(locale.LC_ALL, '')
from datetime import datetime
from dateutil import parser
import pandas as pd

def on_message(wsapp, message):
    print(message)

import os, django

# ================================================================
# Инициализируем модули django
# ================================================================
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
django.setup()
# ================================================================

from django.contrib.auth.models import User
from core.models import UserExchange, UserPortfolio
from core.models import Deal
from core.models import Coin
from django.db.models import F
from django.conf import settings
# from django.conf import global_settings
from datetime import timezone
from datetime import date
from core.redis.redis_helpers import RMessagePriceChange
import re
from decimal import *
# import common_lib.helpers as helpers
import core.common.trade_logic as trade_logic
from django.db import transaction
from common_lib import security
import common_lib.errors as errors


def test_save_delete_trade():
    ret_val, user = security.check_create_user("test","test")
    port = UserPortfolio()
    exch = UserExchange()
    try:
        port.name = "test portfolio"
        port.user = user
        port.save()
        exch.name = "test_exch"
        exch.user = user
        exch.default_portfolio = port
        exch.save()
        trade1, arr_to_save = trade_logic.process_trade(exch,
                                                       port,
                                                       "AAA/BBB",
                                                       "",
                                                       datetime.now(),
                                                       Decimal(10),
                                                       "buy",
                                                       'open',
                                                       Decimal(5.5),
                                                       Decimal(1.0),
                                                       "AAA",
                                                       'test')
        deal_rate_open_1 = trade1.deal.rate_open
        deal_volume_1 = trade1.deal.volume

        # Сохраняем ордер в БД со всем проверками
        if len(arr_to_save) > 0:
            if trade1 is not None and trade1.volume > 0:
                with transaction.atomic():
                    for obj in arr_to_save:
                        obj.save()

        trade1.refresh_from_db()
        print("Открываем позицию")
        print(f"Цена: {trade1.deal.rate_open}, Кол-во: {trade1.deal.volume},"
              f" {trade1.deal.wallet_coin_base} : {trade1.deal.wallet_coin_base.balance_total}, "
              f" {trade1.deal.wallet_coin_quote} : {trade1.deal.wallet_coin_quote.balance_total}")

        trade2, arr_to_save = trade_logic.process_trade(exch,
                                                       port,
                                                       "AAA/BBB",
                                                       "",
                                                       datetime.now(),
                                                       Decimal(15),
                                                       "buy",
                                                       'open',
                                                       Decimal(5.0),
                                                       Decimal(1.0),
                                                       "AAA",
                                                       'test')
        # Сохраняем ордер в БД со всем проверками
        if len(arr_to_save) > 0:
            if trade2 is not None and trade2.volume > 0:
                with transaction.atomic():
                    for obj in arr_to_save:
                        obj.save()

        deal_rate_open_2 = trade2.deal.rate_open
        deal_volume_2 = trade2.deal.volume
        trade2.refresh_from_db()
        print("Увеличиваем позицию")
        print(f"Цена: {trade2.deal.rate_open}, Кол-во: {trade2.deal.volume},"
              f" {trade2.deal.wallet_coin_base} : {trade2.deal.wallet_coin_base.balance_total}, "
              f" {trade2.deal.wallet_coin_quote} : {trade2.deal.wallet_coin_quote.balance_total}")

        trade3, arr_to_save = trade_logic.process_trade(exch,
                                                       port,
                                                       "AAA/BBB",
                                                       "",
                                                       datetime.now(),
                                                       Decimal(20),
                                                       "sell",
                                                       'close',
                                                       Decimal(6.4),
                                                       Decimal(1.0),
                                                       "BBB",
                                                       'test')
        # Сохраняем ордер в БД со всем проверками
        if len(arr_to_save) > 0:
            if trade3 is not None and trade3.volume > 0:
                with transaction.atomic():
                    for obj in arr_to_save:
                        obj.save()

        deal_rate_open_3 = trade3.deal.rate_open
        deal_volume_3 = trade3.deal.volume
        trade3.refresh_from_db()

        print("Частичное закрытие позиции")
        print(f"Цена: {trade3.deal.rate_open}, Кол-во: {trade3.deal.volume},"
              f" {trade3.deal.wallet_coin_base} : {trade3.deal.wallet_coin_base.balance_total}, "
              f" {trade3.deal.wallet_coin_quote} : {trade3.deal.wallet_coin_quote.balance_total}")

        trade_logic.delete_trade(trade3)
        trade1.refresh_from_db()
        print("Отмена частичного закрытия позиции")
        print(f"Цена: {trade1.deal.rate_open}, Кол-во: {trade1.deal.volume},"
              f" {trade1.deal.wallet_coin_base} : {trade1.deal.wallet_coin_base.balance_total}, "
              f" {trade1.deal.wallet_coin_quote} : {trade1.deal.wallet_coin_quote.balance_total}")

        trade_logic.delete_trade(trade2)
        trade1.refresh_from_db()
        print("Отмена увеличения позиции")
        print(f"Цена: {trade1.deal.rate_open}, Кол-во: {trade1.deal.volume},"
              f" {trade1.deal.wallet_coin_base} : {trade1.deal.wallet_coin_base.balance_total}, "
              f" {trade1.deal.wallet_coin_quote} : {trade1.deal.wallet_coin_quote.balance_total}")

        # assert deal_rate_open_1 == trade1.deal.rate_open
        deal_id = trade1.deal.id
        trade_logic.delete_trade(trade1)
        print("Отмена открытия позиции")
        assert Deal.objects.filter(id=deal_id).count() == 0
    finally:
        if exch.pk is not None:
            exch.delete()
        if port.pk is not None:
            port.delete()

def test0(aaa):
    x = 1
    def test():
        print(x)
        print(aaa)
        print(Deal.__name__)
        print(type(Deal))
        d = Deal()
        print(type(d))
        print(isinstance(d, Deal))
    test()

def _read_quotes(file_name) -> pd.DataFrame:
    df = pd.read_csv(file_name, sep=';')
    df.rename(columns={'<DATE>': 'DATE', '<TIME>': 'TIME', '<OPEN>': 'Open', '<HIGH>': 'High', '<LOW>': 'Low',
                       '<CLOSE>': 'Close', '<VOL>': 'Volume'}, inplace=True)
    df['DATE'] = df['DATE'].astype(str)
    df['TIME'] = df['TIME'].astype(str)
    # print(df.head, "\n", df.dtypes)
    df['DateTime'] = pd.to_datetime(df['DATE'] + ' ' + df['TIME'], format='%Y%m%d %H:%M')
    df.set_index('DateTime', inplace=True)
    df = df.drop(['DATE', 'TIME'], axis=1)
    # print(df.head)
    return df


class Constants(Enum):
    WORD_A = 1
    WORD_B = 2

from locales import vocabulary
from locales import ids

import tgbot.bot_keyboards as kb

from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL
from core.reports import helpers

def main():
    ret_val, user = security.check_create_user("svk","svk")
    df_p = helpers.build_df_portfolios(user.id)
    df_p = df_p.sort_index(ascending=False)  # sorting by index
    df_d = helpers.build_df_deals(user.id)
    for index, row in df_p.iterrows():
        df_d.loc[-1] = ['','',index,'','','','','','',row['sum_open'],'','','','',row['current_sum'],row['current_pnl_val'],round(row['current_pnl_prc'],settings.DIGITS_IN_PRC)]
        df_d.index = df_d.index + 1  # shifting index
    df_d = df_d.sort_index(ascending=True)  # sorting by index
    print(df_d)
    # f = Decimal(10.23456)
    # g = Decimal(round(f, 4))
    # print(g)

#    d = Deal.objects.get(415)
#    print(d.sum_current)
    # 415  sum_current
    exit()

    # ROUTES = {
    #     ex_port_key : {
    #         add: "РЕАЛЬНЫЙ МАРШРУТ ADD" for add in ['add', 'создать']
    #         mod: "РЕАЛЬНЫЙ МАРШРУТ MOD" for mod in ['edit', 'редактировать']
    #     } for ex_port_key in ['exchange', 'биржа']
    # }
    # print(ROUTES)
    # ROUTES = {}
    # add_exch = {}
    # mod_exch = {}
    # for add in _T_ALL(Words.CANCEL):
    #     add_exch[add] = "ROUTE_EXCH_ADD"
    # for mod in _T_ALL(Words.POSITIONS):
    #     mod_exch[mod] = "ROUTE_EXCH_MOD"
    #
    # for word in _T_ALL(Words.EXCHANGE):
    #     ROUTES[word] = {}
    #     ROUTES[word].update(add_exch)
    #     ROUTES[word].update(mod_exch)
    #
    # print(ROUTES)
    # exit()

    # rt ={
    #     'exchange': {
    #         'add': 'route_1',
    #         'mod': 'route_2',
    #         'добавить': 'route_1',
    #         'изменить': 'route_2',
    # },
    #     'биржа': {
    #         'add': 'route_1',
    #         'mod': 'route_2',
    #         'добавить': 'route_1',
    #         'изменить': 'route_2',
    #     }
    # }
    #

    # for word in _T_ALL(Words.EXCHANGES):
    #     for operation in _T_ALL(Words.ADD):
    #         ROUTES[word].append()
    #         ROUTES[word][operation] = {}
    #         ROUTES[word][operation].append(ROUTE_EXCHANGE_ADD)
    #     for operation in _T_ALL(Words.MOD):
    #         ROUTES[word] = {}
    #         ROUTES[word][operation] = {}
    #         ROUTES[word][operation] = ROUTE_EXCHANGE_MOD
    #     for operation in _T_ALL(Words.DEL):
    #         ROUTES[word] = {}
    #         ROUTES[word][operation].append(ROUTE_EXCHANGE_DEL)
    #
    #
    # ROUTES = {
    #     key1: {
    #         key2: key1 * key2
    #         for key2 in range(1, 6)
    #     }
    #     for key1 in range(10, 60, 10)
    # }

    arr0 = []
    arr1 = ['aaa','bbb']
    arr2 = [[Words.HELLO, Words.BYE],[Words.PNL, Words.REPORTS]]
    arr3 = [[Words.HELLO, Words.BYE],[Words.PNL, Words.REPORTS, ['xxx', 'yyy']]]
    arr4 = ['aaa', [Words.HELLO, Words.BYE],[Words.PNL, Words.REPORTS, ['xxx', 'yyy']]]
    print(kb.BotKeyboard._get_dimension_of_array(arr0))
    print(kb.BotKeyboard._get_dimension_of_array(arr1))
    print(kb.BotKeyboard._get_dimension_of_array(arr2))
    print(kb.BotKeyboard._get_dimension_of_array(arr3))
    print(kb.BotKeyboard._get_dimension_of_array(arr4))
    exit()

    kb_root = kb.BotKeyboard([[Words.HELLO, Words.BYE],[Words.PNL, Words.REPORTS]], header=[Words.GREET_NEW_USER], footer=[Words.CANCEL])
    print(kb_root.get_strings("ru"))
    print(kb_root.get_strings("en"))
    print(kb_root.get_strings("ru"))
    print(kb_root.get_strings("en"))
    # print(kb_root.all_commands)
    exit()

    print(Constants.WORD_A)
    print(type(Constants.WORD_A))
    print(Constants.WORD_A.value)
    print(type(Constants.WORD_A.value))
    print(Constants.WORD_A.name)
    print(type(Constants.WORD_A.name))
    for x in Constants:
        print(x.value)

    ss = locales.locale.t_str("ru","Hello")
    print(ss)
    ss = locales.locale.t_str("cz","Hello")
    print(ss)
    ss = locales.locale.t_str("ru", errors.ask_admin)
    print(ss)
    ss = locales.locale.t_str("en", errors.ask_admin)
    print(ss)
    ss = locales.locale.t_id("en", locales.ids.Words.GREET_NEW_USER)
    print(ss)
    ss = locales.locale.t_id("ru", locales.ids.Words.GREET_NEW_USER)
    print(ss)
    exit(0)

    quotes = _read_quotes("C:\projects\exports\ETH\\15m.csv")
    row_count = len(quotes)
    # for ix in range(5):
    #     print(quotes.iloc[ix]['Close'])
    #     print(quotes.index[ix])
    dt = pd.Timestamp(year=2023, month=3, day=1, hour=0, minute=30, second=0)
    print(quotes.iloc[2]['Close'])
    print(quotes.loc[dt]['Close'])
    ix = quotes.index.get_loc(dt)
    print(ix)
    print(quotes.iloc[ix]['Close'])

    exit()
    num = Decimal(0e-10)
    print(f"{round(num,10)}")
    print(f"{float(round(num,10)):n}")
    print(f"{float(round(num,10)):g}")
    print(f"{round(num,10):n}")
    print(f"{round(num,10):g}")

    exit()

    users = User.objects.all()
    for user in users:
        print(user)

    exit()

    dict = {}
    dict['wallet'] = 1
    dict['user'] = None
    print(dict['wallet'])
    print(dict['user'])
    exit()

    test_save_delete_trade()
    exit()

    current_date = datetime.now()
    fmt = "%Y-%m-%d"
    print(f"Введите дату и время регистрации сделки (формат: {datetime.now():{fmt}}")
    value = current_date.timestamp()
    print(value)
    int_value = current_date.year * 10000000000 + \
                current_date.month * 100000000 + \
                current_date.day * 1000000 + \
                current_date.hour * 10000 + \
                current_date.minute * 100 + \
                current_date.second
    print(int_value)
    int_value /= 10000000000
    print(int_value)
    exit()
    # df[COL_TRADE] = df[COL_DATE].apply(lambda x: x.value)
    # df[COL_TRADE] = df[COL_TRADE].astype('int64') / 10000
    # df[COL_TRADE] = df[COL_TRADE] + df[COL_VOLUME] * 10000
    # df[COL_TRADE] = df[COL_TRADE] + df[COL_PRICE] * 10000
    # df[COL_TRADE] = df[COL_TRADE].astype('str')
    # df[COL_TRADE] = df[COL_TRADE] + df[COL_PAIR]
    # df[COL_TRADE] = df[COL_TRADE] + str(exch.id)

    print(Coin.objects.count())
    coins = Coin.objects.annotate(newid=F('id') + F('id')).filter(newid__gt=4)
    # .order_by('newid')
    for coin in coins:
        print(f"id = {coin.id}, new_id = {coin.newid}")
    exit()

    cnt = Deal.objects.filter(exchange__user_id=1, active=True).count()
    print(cnt)


    my_st = "Я\nучу; язык,программирования\nPython"
    print(re.split(";|,|\n", my_st))
    my_st = "ACA/USDT"
    print(re.split("/|-", my_st))
    my_st = "ACA-USDT"
    print(re.split("/|-", my_st))
    exit()

    # path1 = excel.portfolio(1)
    mmm = RMessagePriceChange()
    mmm.is_increasing = False
    jsn = mmm.get_json()
    mmm.load_from_json(jsn)

    dt_now = datetime.now()
    dd_now = date.today()
    print(dt_now)
    print(dd_now)
    dt_now = datetime(dt_now.year, dt_now.month, dt_now.day, 0, 0, 0, tzinfo=timezone.utc)
    print(dt_now)
    dt = parser.parse("31.12.2023 18:24").astimezone(timezone.utc)
    # dt = datetime.now(tz=timezone.utc)
    ss = dt.strftime(settings.DATETIME_FORMAT_FULL)
    print(ss)
    dt1 = parser.parse(ss)
    print(dt1.strftime(settings.DATETIME_FORMAT_FULL))
    #path2 = excel.trades(1,"",datetime(2023,3,1,0,0,0),datetime(2023,3,31))
    #print(path2)
    # df = helpers.build_df_deals(1, 'flow')
    # date_1_s = '2022-06-01 05:38:05.086000+00:00'
    # date_2_s = '2023-03-31 06:00:05.086000+00:00'
    # d_1 = datetime.strptime(date_1_s, "%Y-%m-%d %H:%M:%S.%f%z")
    # d_2 = datetime.strptime(date_2_s, "%Y-%m-%d %H:%M:%S.%f%z")
    # coins = ['sol', 'btc', 'eth', 'ada', 'ctx']
    # print(coins)
    # coins.sort()
    # print(coins)
    # # pnls = get_pnl_coin('BTC', d_1, d_2, 1)
    # # print(pnls)
    # # mini_report = ""
    # # for pnl in pnls:
    # #     pair = CoinPair.objects.get(id=pnl['coin_pair'])
    # #     mini_report += f"{pair.symbol} = {round(pnl['total_pnl'], settings.DIGITS_IN_COINS)}{pair.coin_quote.short_ticket}\n"
    # #
    # # print(mini_report)
    # x = Decimal(-3435478.14157835854568652)
    # s = f"{round(x,5):+n}"
    # print(s)
    exit()
    #
    # date_str = '2023-03-10 05:38:05.086000+00:00'
    # dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S.%f%z")
    # now = datetime.now()
    # date_time_str = now.strftime("%Y-%m-%d %H:%M:%S")
    # print(date_time_str)

    # r = requests.get("https://www.okx.cab/api/v5/public/instruments")
    # print(r)
    # print("Спим 10 сек...")
    # time.sleep(10)
    # print("Проснулись и выходим")


    # wsapp = websocket.WebSocketApp("wss://stream.bybit.com/v5/public/spot", on_message=on_message)
    #
    # wsapp.run_forever()
    #
    # while True:  # making a loop
    #     try:  # used try so that if user pressed other than the given key error will not be shown
    #         if keyboard.is_pressed('q'):  # if key 'q' is pressed
    #             print('You Pressed A Key!')
    #             break  # finishing the loop
    #     except:
    #         break  # if user pressed a key other than the given key the loop will break


if __name__ == "__main__":
    main()


# import os, django
#
# # ================================================================
# # Инициализируем модули django
# # ================================================================
# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
# django.setup()
# # ================================================================
#
# from core.tasks import do_constantly
#
# def main():
#     t = do_constantly.apply_async()
#     print(t)
#
# if __name__ == "__main__":
#     main()

# import redis
#
# r = redis.Redis(host='172.29.235.204', port=6379, db=0)
# r.set('test_py_key', 'test py value')
#
# redis_get = r.get('test_py_key')
# print(redis_get)

# from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
# from telegram.ext import Updater, CommandHandler, CallbackQueryHandler

# import logging
#
# logging.basicConfig(
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
# )
# logger = logging.getLogger(__name__)

# from rocketry import Rocketry
# from rocketry.args import Config
# sheduler = Rocketry()
#
#
# @sheduler.task('every 10 seconds', execution='thread')
# def do_constantly():
#     print("Sheduled task is done")
#
#
# sheduler.task('every 10 seconds', command='python testTasks.py')
#
#
# if __name__ == "__main__":
#     sheduler.run()
# def start(update, _):
#     keyboard = [
#         [
#             InlineKeyboardButton("Option 1", callback_data='1'),
#             InlineKeyboardButton("Option 2", callback_data='2'),
#         ],
#         [InlineKeyboardButton("Option 3", callback_data='3')],
#     ]
#     reply_markup = InlineKeyboardMarkup(keyboard)
#     # для версии 13.x
#     update.message.reply_text('Пожалуйста, выберите:', reply_markup=reply_markup)
#     # для версии 20.x необходимо использовать оператор await
#     # await update.message.reply_text('Пожалуйста, выберите:', reply_markup=reply_markup)
#
#
# def button(update, _):
#     query = update.callback_query
#     variant = query.data
#
#     # `CallbackQueries` требует ответа, даже если
#     # уведомление для пользователя не требуется, в противном
#     #  случае у некоторых клиентов могут возникнуть проблемы.
#     # смотри https://core.telegram.org/bots/api#callbackquery.
#     query.answer()
#     # для версии 20.x необходимо использовать оператор await
#     # await query.answer()
#
#     # редактируем сообщение, тем самым кнопки
#     # в чате заменятся на этот ответ.
#     query.edit_message_text(text=f"Выбранный вариант: {variant}")
#     # для версии 20.x необходимо использовать оператор await
#     # await query.edit_message_text(text=f"Выбранный вариант: {variant}")
#
#
# def help_command(update, _):
#     update.message.reply_text("Используйте `/start` для тестирования.")
#     # для версии 20.x необходимо использовать оператор await
#     # await update.message.reply_text("Используйте `/start` для тестирования.")
#
#
# if __name__ == '__main__':
#     # в версии 13.x создаются 2 объекта:
#     # `updater` и диспетчер `app`
#     updater = Updater("5847353059:AAGBEPXG-6gaFqa0mDlLxBZuQ_DMD5Jf4Os")
#     app = updater.dispatcher
#     # для версии 20.x необходимо создать только 1 объект
#     # приложение через `Application.builder()`
#     # app = Application.builder().token("TOKEN").build()
#
#     app.add_handler(CommandHandler('start', start))
#     app.add_handler(CallbackQueryHandler(button))
#     app.add_handler(CommandHandler('help', help_command))
#
#     # Запуск бота в версии 13.x происходит
#     # через объект `updater`
#     updater.start_polling()
#     updater.idle()
#
#     # Запуск бота в версии 20.x
#     # app.run_polling()







# import os
# from telegram.ext import Application
# from telegram import Update, ReplyKeyboardMarkup  # ReplyKeyboardRemove,
# from telegram.constants import ParseMode
# from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext, CallbackQueryHandler  # Updater, CommandHandler
# # from telegram import InlineKeyboardButton, InlineKeyboardMarkup
# import tgbot.bot_keyboards as keyboards
# from core.models import UserExchange
# from core.models import UserPortfolio
# from tgbot.models import TelegramUser
# from django.conf import settings
# import core.common.exch_lib as exch_lib
# from common_lib import errors
# from asgiref.sync import sync_to_async
# import core.common.constants as constants
# from core.common import data_loader as data_loader
# from django.db.models.query import QuerySet
# from tgbot import bot_helpers
#
# # from common_lib import errors
# # from django.conf import settings
# # from django.db import transaction
# # from tgbot.models import TelegramUser
# # from django.contrib.auth.models import User
# import logging
# logger = logging.getLogger(__name__)
# bot_app: Application
#
# ROUTES = {UserExchange.Meta.verbose_name:{
#                 constants.ADD: "exchange_add",
#                 constants.MOD: "exchange_mod",
#                 constants.DEL: "exchange_del"
#                 },
#           UserPortfolio.Meta.verbose_name:{
#                 constants.ADD: "portfolio_add",
#                 constants.MOD: "portfolio_mod",
#                 constants.DEL: "portfolio_del"
#                 }
#          }
#
# ROUTE_PORTFOLIO_ADD = {
#     "start": {
#         "next_state": {
#             "send_message": "Введите наименование нового портфеля",
#             "name": "enter_name",
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_cancel},
#         "cancel": {
#             "send_message": "Отмена",
#             "name": ConversationHandler.END,
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_settings_l1},
#         "error": {
#             "send_message": "Отмена",
#             "name": ConversationHandler.END,
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_settings_l1}},
#     "enter_name": {
#         "next_state": {
#             "send_message": "Портфель создан",
#             "name": ConversationHandler.END,
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_settings_l1},
#         "cancel": {
#             "send_message": "Отмена",
#             "name": ConversationHandler.END,
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_settings_l1},
#         "error": {
#             "send_message": "Отмена",
#             "name": ConversationHandler.END,
#             "reply_markup_type": "const",
#             "reply_markup_val": keyboards.kb_settings_l1}},
#     }
#
# ROUTE_PORTFOLIO_MOD = {
#     "start": {
#         "next_state": {
#             "send_message": "Выберите портфель для редактирования",
#             "name": "choose_name",
#             "reply_markup_type": "eval",
#             "reply_markup_val": "keyboards.get_portfolios_inline_kb(tg_user_id)"},
#         "send_message": "Выберите портфель для редактирования",
#         "next_state": {"name": "choose_name", "reply_markup": },
#         "cancel": ConversationHandler.END, "error": ConversationHandler.END},
#     "choose_name": {
#         "send_message": "Портфель отредактирован",
#         "next_state": {"name": ConversationHandler.END, "reply_markup": keyboards.kb_settings_l1},
#         "cancel": ConversationHandler.END, "error": ConversationHandler.END}
# }
#
# ROUTE_PORTFOLIO_DEL = {
#     "start": {
#         "send_message": "Выберите портфель для удаления",
#         "next_state": {"name": "choose_name", "reply_markup": keyboards.get_portfolios_inline_kb},
#         "cancel": ConversationHandler.END, "error": ConversationHandler.END},
#     "choose_name": {
#         "send_message": "Вы уверены что хотите удалить выбранный портфель?",
#         "next_state": {"name": "choose_confirm_del", "reply_markup": keyboards.kb_yes_no_inline},
#         "cancel": ConversationHandler.END, "error": ConversationHandler.END}
#     "choose_confirm_del": {"next": ConversationHandler.END, "cancel": ConversationHandler.END, "error": ConversationHandler.END}
#     }
#
# ROUTE_EXCHANGE_ADD = {
#     "start": {"next": "enter_name", "cancel": ConversationHandler.END, "error": ConversationHandler.END},
#     "enter_name": {"next": ConversationHandler.END, "cancel": ConversationHandler.END, "error": ConversationHandler.END}
#     }
#
#
# def setup_handlers(application):
#     global bot_app
#     bot_app = application
#     application.add_handler(MessageHandler(filters.Regex(constants.SETTINGS), choose_desirable_menu))
#     application.add_handler(MessageHandler(filters.Regex(constants.ROOT_MENU), return_main_menu))
#     # Диалог добавления и изменения биржи/портфеля
#     application.add_handler(
#         ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.EXCHANGES), start_choose_mode),
#                                           MessageHandler(filters.Regex(constants.PORTFOLIOS), start_choose_mode)],
#                             states={
#                                 "choose_mode": [CallbackQueryHandler(choose_mode_callback)],
#                                 "choose_exchange_type": [CallbackQueryHandler(choose_exchange_type_callback)],
#                                 "choose_exchange_to_add": [CallbackQueryHandler(choose_exchange_to_add_callback)],
#                                 "choose_exchange_to_modify": [CallbackQueryHandler(choose_exchange_to_modify_callback)],
#                                 "enter_name": [MessageHandler(filters.TEXT, enter_portfolio_name)],
#                                 "enter_api_key": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_api_key)],
#                                 "enter_sec_key": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_sec_key)],
#                                 "enter_password": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_password)],
#                                 "enter_confirm_reg_keys": [
#                                     MessageHandler(filters.Regex(constants.NO), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_confirm_reg_keys)],
#                             },
#                             fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1)]
#                             )
#        )
#     # Диалог удаления ключей
#     application.add_handler(
#         ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.DEL_USER_EXCHANGE), start_del_keys)],
#                             states={
#                                 "enter_exchange_to_del": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_exchange_to_del)],
#                                 "enter_confirm_del_keys": [
#                                     MessageHandler(filters.Regex(constants.NO), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, enter_confirm_del_keys)],
#                             },
#                             fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1)]
#                             )
#     )
#     # Диалог загрузки сделок
#     application.add_handler(
#         ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.LOAD_TRADES), start_load_trades)],
#                             states={
#                                 "choose_exchange_to_load_trades": [
#                                     CallbackQueryHandler(choose_exchange_to_load_trades),
#                                     # MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     # MessageHandler(filters.TEXT, enter_exchange_to_load_trades)
#                                 ],
#                                 "choose_file_format": [
#                                     CallbackQueryHandler(choose_file_format),
#                                     # MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     # MessageHandler(filters.TEXT, enter_file_format)
#                                 ],
#                                 "upload_file": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.Document.ALL, upload_file)],
#                                 "load_trades": [
#                                     MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
#                                     MessageHandler(filters.TEXT, load_trades)],
#                             },
#                             fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1)]
#                             )
#        )
#     application.add_handler(MessageHandler(filters.Regex(constants.REPORT_CONFIG), _report_config))
#
#
# async def choose_desirable_menu(update: Update, _):
#     await update.message.reply_text(text="Выберите в меню нужный пункт", reply_markup=keyboards.kb_settings_l1)
#
#
# async def return_main_menu(update: Update, _):
#     await update.message.reply_text(text="Возврат в главное меню", reply_markup=keyboards.kb_root)
#
#
# # region =================================== Добавление/редактирование биржи/портфеля ==================================
# async def start_choose_mode(update: Update, context: CallbackContext):
#     context.user_data['subject'] = update.message.text
#     await update.message.reply_text("Что делаем?", parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_crud_inline)
#     return "choose_mode"
#
#
# async def choose_mode_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     mode = query.data
#
#     try:
#         chat_id = await bot_helpers.extract_chat_id(query)
#         await query.answer()
#         context.user_data['mode'] = mode
#         if mode == constants.ADD:
#             await query.edit_message_text(text=query.data)
#             await bot_app.bot.send_message(chat_id=chat_id,
#                                            text=f"Введите наименование",
#                                            parse_mode=ParseMode.HTML,
#                                            reply_markup=keyboards.kb_cancel)
#             return "enter_name"
#         elif mode == constants.MOD or mode == constants.DEL:
#             if context.user_data['mode'] == UserExchange.Meta.verbose_name:
#                 return _start_choose_exchange(update, context)
#             else:
#                 return _start_choose_portfolio(update, context)
#         else:
#             raise Exception(f"Неизвестный режим. Допустимо: {constants.ADD}, {constants.DEL}, {constants.DEL}")
#
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
#
#
# async def enter_name(update: Update, context: CallbackContext):
#     try:
#         if update.message.text == constants.CANCEL:
#             return ConversationHandler.END
#
#         context.user_data['name'] = update.message.text
#
#
#     except KeyError:
#         tg_user_id = update.effective_user.id
#         portfolio = UserPortfolio()
#         portfolio.user = await sync_to_async(TelegramUser.get_django_user)(tg_user_id)
#
#     try:
#         portfolio.name = update.message.text
#         await sync_to_async(portfolio.save)()
#         msg = "Ваш портфель переименован." if context.user_data['mode'] == constants.MOD_USER_EXCHANGE else "Портфель создан"
#         await update.message.reply_text(msg,
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_settings_l1)
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_settings_l1)
#     return ConversationHandler.END
#
#
#
# async def _start_enter_name(update: Update, context: CallbackContext):
#     await update.message.reply_text("Выберите название биржи/портфеля для удаления.",
#                                     parse_mode=ParseMode.HTML, reply_markup=kb)
#
#
# async def _start_choose_exchange(update: Update, context: CallbackContext):
#     # context.user_data['mode'] = update.message.text
#     kb = await sync_to_async(keyboards.get_exchange_wallets_inline_kb)(update.effective_user.id)
#     if kb is None:
#         await update.message.reply_text("Отсутствуют зарегистрированные биржи/кошельки",
#                                         parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_settings_l1)
#     else:
#         await update.message.reply_text("Выберите название биржи/портфеля для изменения",
#                                         parse_mode=ParseMode.HTML, reply_markup=kb)
#
#
# async def _start_choose_portfolio(update: Update, context: CallbackContext):
#     pass
#
#
# async def start_choose_exch_type(update: Update, context: CallbackContext):
#     context.user_data['mode'] = update.message.text
#     await update.message.reply_text("Биржа или портфель?", parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_exchange_portfolio_cancel_inline)
#     return "choose_exchange_type"
#
#
# async def start_choose_exchange(update: Update, context: CallbackContext):
#     await _start_choose_exchange(context, update)
#     return "choose_exchange_to_modify"
#
#
# async def choose_exchange_type_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     exchange_type = query.data
#     await query.answer()
#     context.user_data['exchange_type'] = exchange_type
#     chat_id = await bot_helpers.extract_chat_id(query)
#     tg_user_id = update.effective_user.id
#     if exchange_type == constants.CANCEL:
#         await query.edit_message_text(text=f"Отмена.")
#         return ConversationHandler.END
#     elif exchange_type == UserExchange.Meta.verbose_name:
#         # Создаем или редактируем биржу
#         if context.user_data['mode'] == constants.ADD_USER_EXCHANGE:
#             msg = "Сздание новой записи о бирже и добавление ключей.\n" \
#                   "Ключи должны быть с правами чтения спотовых сделок\n" \
#                   "Выбарите наименование биржи из списка поддерживаемых системой."
#             await query.edit_message_text(text=msg,
#                                           reply_markup=keyboards.kb_exchanges_inline)
#             return "choose_exchange_to_add"
#         else:
#             msg = "Редактирование существующей записи о бирже и замена ключей.\n" \
#                   "Ключи должны быть с правами чтения спотовых сделок"
#             await query.edit_message_text(text=msg,
#                                           reply_markup=keyboards.get_exchanges_inline_kb(tg_user_id))
#             return "choose_exchange_to_modify"
#     else:
#         # Создаем или редактируем портфель
#         await query.edit_message_text(text=f"Создаем портфель.")
#         await bot_app.bot.send_message(chat_id=chat_id,
#                                        text=f"Введите название портфеля",
#                                        parse_mode = ParseMode.HTML,
#                                        reply_markup=keyboards.kb_cancel)
#         return "enter_portfolio_name"
#
#
# async def choose_exchange_to_add_callback(update: Update, context: CallbackContext):
#     # if update.message.text not in settings.SUPPORTED_EXCHANGES:
#     query = update.callback_query
#     exchange_name = query.data
#
#     try:
#         # Сохраняем объект
#         chat_id = await bot_helpers.extract_chat_id(query)
#         await query.answer()
#         context.user_data['exchange'] = exchange_name
#         # Переходим к вводу ключей
#         await query.edit_message_text(text=f"Выбрана биржа {exchange_name}")
#         await bot_app.bot.send_message(chat_id=chat_id,
#                                        text=f"Введите API key, который вы сделали для себя на бирже.",
#                                        parse_mode = ParseMode.HTML,
#                                        reply_markup=keyboards.kb_cancel)
#         return "enter_api_key"
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#
#
# async def enter_exchange_to_add(update: Update, context: CallbackContext):
#     # if update.message.text not in settings.SUPPORTED_EXCHANGES:
#     result = await _enter_exchange(update, context)
#     if not result:
#         return "enter_exchange_to_add"
#
#     try:
#         await update.message.reply_text("Введите Api key", parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#
#     return "enter_api_key"
#
#
# async def choose_exchange_to_modify_callback(update: Update, context: CallbackContext):
#     # if update.message.text not in settings.SUPPORTED_EXCHANGES:
#     query = update.callback_query
#     exchange_name = query.data
#     tg_user_id = update.effective_user.id
#     chat_id = await bot_helpers.extract_chat_id(query)
#
#     try:
#         if exchange_name == constants.CANCEL:
#             await query.edit_message_text(text=f"Отмена.")
#             return ConversationHandler.END
#
#         ret, exch = await sync_to_async(UserExchange.find_exchange_for_tguser)(tg_user_id, exchange_name)
#         if ret is False:
#             await query.edit_message_text(text="Выбранная биржа/кошелек не найдена. Повторите выбор.",
#                                           reply_markup=keyboards.get_exchange_portfolios_inline_kb(tg_user_id))
#             return "choose_exchange_to_modify"
#         elif ret is None:
#             raise Exception(exch)
#         # Сохраняем объект
#         await query.answer()
#         context.user_data['exchange'] = exchange_name
#         context.user_data['exchange_obj'] = exch
#         if exch.exchange_type == UserExchange.TYPE_EXCHANGE:
#             # Переходим к вводу ключей
#             await query.edit_message_text(text=f"Выбрана биржа {exchange_name}")
#             await bot_app.bot.send_message(chat_id=chat_id,
#                                            text=f"Введите API key, который вы сделали для себя на бирже.",
#                                            parse_mode=ParseMode.HTML,
#                                            reply_markup=keyboards.kb_cancel)
#             return "enter_api_key"
#         else:
#             # Переходим к вводу имени (изменение имени)
#             await query.edit_message_text(text=f"Выбран кошелек {exchange_name}")
#             await bot_app.bot.send_message(chat_id=chat_id,
#                                            text=f"Введите новое наименование вашего кошелька",
#                                            parse_mode=ParseMode.HTML,
#                                            reply_markup=keyboards.kb_cancel)
#             return "enter_portfolio_name"
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#
#     return "enter_api_key"
#
#
# async def enter_api_key(update: Update, context: CallbackContext):
#     context.user_data['api_key'] = update.message.text
#     await update.message.reply_text("Введите Secret key, который вы сделали для себа на бирже",
#                                     parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_cancel)
#     return "enter_sec_key"
#
#
# async def enter_sec_key(update: Update, context: CallbackContext):
#     context.user_data['sec_key'] = update.message.text
#     await update.message.reply_text("Введите пароль для ключа. Если пароль отсутствует - введите знак '-'",
#                                     parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_cancel)
#     return "enter_password"
#
#
# async def enter_password(update: Update, context: CallbackContext):
#     msg = f"Проверьте введенные данные. Биржа: {context.user_data['exchange']}. " \
#           f"api_key: {context.user_data['api_key']} " \
#           f"secret_key: {context.user_data['sec_key']}."
#     if update.message.text == "-":
#         context.user_data['password'] = ""
#         msg = msg + ". Пароль не установлен"
#     else:
#         context.user_data['password'] = update.message.text
#         msg = msg + ". Пароль: " + update.message.text
#     msg = msg + ". Все правильно?"
#     await update.message.reply_text(msg, parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_yes_no)
#     return "enter_confirm_reg_keys"
#
#
# async def enter_confirm_reg_keys(update: Update, context: CallbackContext):
#     tg_user_id = update.effective_user.id
#     exch_name = context.user_data['exchange']
#     api_key = context.user_data['api_key']
#     sec_key = context.user_data['sec_key']
#     passwd = context.user_data['password']
#     exch_type = context.user_data['exchange_type']
#     try:
#         if update.message.text != constants.YES:
#             await update.message.reply_text("Подтверждение не получено. Процесс отменен.",
#                                             parse_mode=ParseMode.HTML,
#                                             reply_markup=keyboards.kb_settings_l1)
#             return ConversationHandler.END
#         else:
#             if context.user_data['mode'] == constants.ADD_USER_EXCHANGE:
#                 # создание новой биржи
#                 result, exch = await sync_to_async(UserExchange.create_exchange_by_tguser)(
#                     telegram_user_id=tg_user_id,
#                     name=exch_name,
#                     api_key=api_key,
#                     sec_key=sec_key,
#                     passwd=passwd,
#                     exchange_type=exch_type)
#             else:
#                 # редактирование существующей биржи
#                 result, exch = await sync_to_async(UserExchange.find_exchange_for_tguser)(tg_user_id, exch_name)
#                 if result is True:
#                     exch.api_key = api_key
#                     exch.sec_key = sec_key
#                     exch.passwd = passwd
#                 elif result is False:
#                     logger.error(exch)
#                     await update.message.reply_text(text=exch, reply_markup=keyboards.kb_settings_l1)
#                     return ConversationHandler.END
#                 elif result is None and settings.DEBUG is True:
#                     logger.error(exch)
#                     await update.message.reply_text(text=exch, reply_markup=keyboards.kb_settings_l1)
#                     return ConversationHandler.END
#                 else:
#                     logger.error(exch)
#                     return ConversationHandler.END
#                 await sync_to_async(exch.save)()
#
#         if context.user_data['mode'] == constants.ADD_USER_EXCHANGE:
#             msg = f"Регистрация ключей для биржи {context.user_data['exchange']} успешно завершена."
#         else:
#             msg = f"Замена ключей для биржи {context.user_data['exchange']} успешно завершена."
#         await update.message.reply_text(
#                             msg,
#                             parse_mode=ParseMode.HTML,
#                             reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#
#         return ConversationHandler.END
# # endregion
#
#
# def builld_kb_exchanges(user_tg_id: int) -> ReplyKeyboardMarkup | None:
#     """
#     Формирование меню со списком бирж пользователя
#     :param user_tg_id: телеграмм-id пользователя
#     :return:
#     """
#     exchs = UserExchange.get_exchanges_for_tguser(user_tg_id)
#     keys = ()
#     for exch in exchs:
#         keys += (exch.name,)
#     if len(keys) == 0:
#         return None
#     else:
#         return ReplyKeyboardMarkup([keys, ('Отменить',)], resize_keyboard=True)
#
#
# # region =================================== Удаление биржи/портфеля ===================================
# async def start_del_keys(update: Update, _):
#     kb = await sync_to_async(builld_kb_exchanges)(update.effective_user.id)
#     if kb is None:
#         await update.message.reply_text("Отсутствуют зарегистрированные биржи/кошельки",
#                                         parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_settings_l1)
#     else:
#         await update.message.reply_text("Выберите название биржи/портфеля для удаления.",
#                                         parse_mode=ParseMode.HTML, reply_markup=kb)
#     return "enter_exchange_to_del"
#
#
# async def enter_exchange_to_del(update: Update, context: CallbackContext):
#     context.user_data['exchange'] = update.message.text
#     msg = f"Будут удалена запись для биржи/портфеля {update.message.text}."
#     if len(update.message.text) < 3:
#         msg = msg + "Очень короткое название. Вы уверены что все правильно?"
#     else:
#         msg = msg + ". Все правильно?"
#
#     await update.message.reply_text(msg, reply_markup=keyboards.kb_yes_no)
#     # keyboard = [
#     #     [
#     #         InlineKeyboardButton("Удалить", callback_data='yes'),
#     #         InlineKeyboardButton("Отменить", callback_data='no'),
#     #     ],
#     # ]
#     # reply_markup = InlineKeyboardMarkup(keyboard)
#     # # для версии 13.x
#     # update.message.reply_text('Пожалуйста, выберите:', reply_markup=reply_markup)
#
#     # update.message.reply_text(msg, parse_mode=ParseMode.HTML,
#     #                           reply_markup=keyboards.kb_yes_no)
#     return "enter_confirm_del_keys"
#
#
# async def enter_confirm_del_keys(update: Update, context: CallbackContext):
#     if update.message.text != constants.YES:
#         await update.message.reply_text("Подтверждение не получено. Процесс отменен.",
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#     else:
#         result, exch_or_error = await sync_to_async(UserExchange.delete_exchange_by_tguser)(
#                                         telegram_user_id=update.effective_user.id,
#                                         name=context.user_data['exchange'],
#                                         )
#         if result is True:
#             await update.message.reply_text(
#                                 f"Удаление ключей для биржи {context.user_data['exchange']} успешно завершена.",
#                                 parse_mode=ParseMode.HTML,
#                                 reply_markup=keyboards.kb_settings_l1)
#             msg = f"Удалены ключи. Telegram_user={update.effective_user.name}. Биржа={context.user_data['exchange']}"
#             logger.info(msg)
#         else:
#             logger.error(exch_or_error)
#             if settings.DEBUG is True and exch_or_error != "":
#                 await update.message.reply_text(text=exch_or_error, reply_markup=keyboards.kb_settings_l1)
#             else:
#                 await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
# # endregion
#
#
# # region =================================== Загрузка сделок ===================================
# # "enter_exchange_to_load_trades"
# # "enter_file_format"
# # "upload_file"
# # "enter_confirm_load_trades"
#
# async def start_load_trades(update: Update, context: CallbackContext):
#     await _start_choose_exchange(context, update)
#     return "choose_exchange_to_load_trades"
#
#
# # async def start_load_trades(update: Update, _):
# #     try:
# #         await update.message.reply_text("Введите название биржи", parse_mode=ParseMode.HTML,
# #                                         reply_markup=keyboards.kb_exchanges_and_cancel)
# #         return "enter_exchange_to_load_trades"
# #     except Exception as ex:
# #         logger.error(ex)
# #         if settings.DEBUG is True:
# #             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
# #         else:
# #             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
# #         return ConversationHandler.END
# #
#
# async def choose_exchange_to_load_trades(update: Update, context: CallbackContext):
#     # if update.message.text not in settings.SUPPORTED_EXCHANGES:
#     query = update.callback_query
#     exchange_name = query.data
#     chat_id = await bot_helpers.extract_chat_id(query)
#
#     try:
#         # Сохраняем объект
#         await query.answer()
#         if exchange_name == constants.CANCEL:
#             await query.edit_message_text(text="Загрузка отменена", parse_mode=ParseMode.HTML)
#             return ConversationHandler.END
#         context.user_data['exchange'] = exchange_name
#         # Переходим к вводу ключей
#         await query.edit_message_text(text=f"Выберите формат файла",
#                                       reply_markup=keyboards.kb_file_formats_and_cancel_inline)
#         return "choose_file_format"
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await bot_app.bot.send_message(chat_id=chat_id,
#                                            text=str(ex),
#                                            reply_markup=keyboards.kb_settings_l1)
#         else:
#             await bot_app.bot.send_message(chat_id=chat_id,
#                                            text=errors.ask_admin,
#                                            reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#
#
# async def choose_file_format(update: Update, context: CallbackContext):
#     try:
#         query = update.callback_query
#         file_format = query.data
#         await query.answer()
#
#         if file_format == constants.CANCEL:
#             await query.edit_message_text(text="Загрузка отменена", parse_mode=ParseMode.HTML)
#             return ConversationHandler.END
#
#         context.user_data['file_format'] = file_format
#         if file_format == constants.FILE_FORMAT_GENERAL:
#             msg = "Выбран общий формат загрузки - текстовый файл с разделителем ;\n" \
#                   "Поля в файле: Date; Pair; Direction; Price; Volume; Fees; TradeId; OrderId:.\n" \
#                   "Если TradeId или OrderId отсутствуют - будут сформированы автоматически.\n" \
#                   "Количество колонок в заголовке (по сути - количество разделителей) должно строго равняться количеству колонок с данными.\n"
#         elif file_format == constants.FILE_FORMAT_BYBIT:
#             msg = "Выбран файл формата биржи ByBit - файл excel, который выгружается с сайта Bybit, " \
#                   "из раздела истории ордеров (transactionRecord)."
#         else:
#             await query.edit_message_text(text=f"Задан некорректный формат файла. Выберите один из предложенных.",
#                                           reply_markup=keyboards.kb_file_formats_and_cancel_inline)
#             return "choose_file_format"
#
#         chat_id = await bot_helpers.extract_chat_id(query)
#         await query.edit_message_text(text=f"Загрузка файла. {context.user_data['exchange']}. "
#                                            f"Формат - {context.user_data['file_format']}")
#         await bot_app.bot.send_message(chat_id=chat_id,
#                                        text="Выберите и загрузите файл",
#                                        reply_markup=keyboards.kb_settings_l1)
#         return "upload_file"
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#
#
# async def upload_file(update: Update, context: CallbackContext):
#     try:
#         file_id = update.message.document.file_id
#         file_name = settings.TMP_PATH.joinpath(file_id)
#         new_file = await bot_app.bot.get_file(file_id)
#         file_path = await new_file.download_to_drive(file_name)
#         context.user_data['file_path'] = str(file_path)
#
#         await update.message.reply_text(f"Начинаем обработку загруженного файла?", parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_yes_no)
#         return "load_trades"
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#         return ConversationHandler.END
#
#
# async def load_trades(update: Update, context: CallbackContext):
#     tg_user_id = update.effective_user.id
#     exch_name = context.user_data['exchange']
#     file_format = context.user_data['file_format']
#     file_path = context.user_data['file_path']
#     if update.message.text != constants.YES:
#         await update.message.reply_text("Подтверждение не получено. Процесс отменен.",
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_settings_l1)
#     else:
#         try:
#             if file_format == constants.FILE_FORMAT_GENERAL:
#                 await sync_to_async(data_loader.load_deals_general)(file_path, exch=exch_name, tg_user_id=str(tg_user_id))
#             elif file_format == constants.FILE_FORMAT_BYBIT:
#                 await sync_to_async(data_loader.load_deals_bybit)(file_path, exch_name)
#             else:
#                 msg = f"Неизвестный формат файла!"
#             msg = f"Загрузка файла с трейдами успешно завершена."
#             await update.message.reply_text(
#                                 msg,
#                                 parse_mode=ParseMode.HTML,
#                                 reply_markup=keyboards.kb_settings_l1)
#         except Exception as ex:
#             logger.error(ex)
#             if settings.DEBUG is True:
#                 await update.message.reply_text(text=str(ex), reply_markup=keyboards.kb_settings_l1)
#             else:
#                 await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
#     # В любом случае удаляем полученный файл, дабы не захламлять папки
#     os.remove(file_path)
#     return ConversationHandler.END
# # endregion
#
#
# # region =================================== Служебные методы ===================================
# async def cancel_dialog_menu_root(update: Update, context: CallbackContext):
#     await update.message.reply_text(text='Процесс прерван', reply_markup=keyboards.kb_root)
#     return ConversationHandler.END
#
#
# async def cancel_dialog_menu_settings_l1(update: Update, context: CallbackContext):
#     await update.message.reply_text(text='Процесс прерван', reply_markup=keyboards.kb_settings_l1)
#     return ConversationHandler.END
#
#
# async def _report_config(update: Update, context: CallbackContext):
#     rep = f"Телеграм: {update.effective_user.name}. id = {update.effective_user.id}. chat_id = {update.effective_chat.id}\n"
#     res, user_or_error = await sync_to_async(TelegramUser.find_django_user)(update.effective_user.id)
#     if res is True:
#         rep = rep + f"Системное имя: {user_or_error.username}\n"
#     else:
#         if settings.DEBUG is True:
#             await update.message.reply_text(text=user_or_error, reply_markup=keyboards.kb_settings_l1)
#         else:
#             await update.message.reply_text(text="Ошибка при поиске пользователя", reply_markup=keyboards.kb_settings_l1)
#
#     exchanges: QuerySet = await sync_to_async(UserExchange.get_exchanges_for_tguser)(update.effective_user.id)
#     exchanges = exchanges.order_by('exchange_type')
#
#     # Встроенную функцию делаем поскольку при обращении к QuerySet используются синхронные функции, а у нас асинхронный контекст
#     def read_keys(exchs) -> str:
#         ks = ""
#         if len(exchs) <= 0:
#             ks = ks + f"Биржевых ключей не зарегистрировано\n"
#         else:
#             ks = ks + f"Зарегистрированы:\n"
#
#             exch_type_descr = ""
#             for exch in exchs:
#                 ks = ks + f" - {exch.name}\n"
#         return ks
#
#     keys = await sync_to_async(read_keys)(exchanges)
#     rep += keys
#     await update.message.reply_text(text=rep, reply_markup=keyboards.kb_settings_l1)
#     return ConversationHandler.END
#
#
# async def _enter_exchange(update: Update, context: CallbackContext):
#     try:
#         if exch_lib.is_exists(update.message.text) is False:
#             await update.message.reply_text("Недопустимое название биржи. Введите еще раз.", parse_mode=ParseMode.HTML,
#                                             reply_markup=keyboards.kb_exchanges)
#             return False
#         if exch_lib.is_active(update.message.text) is False:
#             await update.message.reply_text("Биржи в настоящее время не активна. Введите еще раз.",
#                                             parse_mode=ParseMode.HTML,
#                                             reply_markup=keyboards.kb_exchanges)
#             return False
#
#         context.user_data['exchange'] = update.message.text
#         return True
#     except Exception as ex:
#         logger.error(ex)
#         if settings.DEBUG:
#             await update.message.reply_text(str(ex), parse_mode=ParseMode.HTML,
#                                             reply_markup=keyboards.kb_cancel)
#         else:
#             await update.message.reply_text(errors.ask_admin, parse_mode=ParseMode.HTML,
#                                             reply_markup=keyboards.kb_cancel)
#         return False
#
# # endregion
#
# # todo: раскомментить строки в bot.py 133,135,136,3151

    # class CBase:
    #     def f1(self):
    #         print("CBase:f1")
    #     def f2(self):
    #         self.f1()
    #
    # class CChild(CBase):
    #     def f1(self):
    #         print("CChild:f1")
    #
    # cc =CChild()
    # cc.f1()
    # cc.f2()
    # exit()
