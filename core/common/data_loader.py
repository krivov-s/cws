import os
from decimal import *
from datetime import datetime, timedelta, timezone
from django.conf import settings
from django.db import transaction
from django.contrib.auth.models import User
# from core.common import exch_lib
from core.models import UserExchange
from core.models import UserPortfolio
# from core.models import Trade
from core.models import WalletTransaction, WalletTransactionType
from core.common import trade_logic
from core.redis import redis_global as redis_server
import pandas as pd
from openpyxl import load_workbook
from core.common.trade_logic import Source
from tgbot.models import TelegramUser
# from django.conf import settings
# from core.models import Trade
# import openpyxl

import logging
logger = logging.getLogger(__name__)

# import csv
# from datetime import datetime
# import numpy as np
# from core.common.classes import Order
# from django.contrib.auth.models import User
# from core.models import UserExchange

FMT_GENERAL = 'general'
FMT_BYBIT = 'bybit'
COL_DATE = 'Date'
COL_PAIR = 'Pair'
COL_DIR = 'Direction'
COL_PRICE = 'Price'
COL_VOLUME = 'Volume'
COL_COMISS = 'Fees'
COL_ORDER = 'OrderId'
COL_TRADE = 'TradeId'
COL_PORTFOLIO = 'Portfolio'
COL_EXCHANGE = 'Exchange'
COL_ROWNUM_ORIG = 'row_num_original'


def load_deals_general(filename, exch: UserExchange | str | None, csv_delimeter: str = ";", etc: int = 0,
                       tg_user_id: str = "", user: User | None = None) -> None:
    """
    Загрузка файла с покупками/продажами/пополнениями/выводами в общем (универсальном) формате.
    Первая строка - заголовки колонок. В ней не должно быть лишних пробелов, пропусков, знаков препинания
    Количество колонок в заголовке (по сути - количество разделителей) должно строго равняться количеству колонок с данными.
    Если в конце стоит лишний разделитель - колонки сдвинутся, будет ошибка загрузки.
    Обязательные поля (колонки):
        - Date - дата/время совершения сделки/пополнения/вывода в UTC, формат: YYYY-MM-DD HH:MM:SS. ФОРМАТ СТРОГО ТАКОЙ!!!
        - Pair - торговая пара в формате BTC/USDT или монета пополнения/вывода
        - Direction - buy/sell/Покупка/Продажа/deposit/withdrawal/пополнение/вывод
        - Price - цена покупки/продажи (для пополнения/вывода - не указывается)
        - Volume - объем сделки (кол-во базовых монет)/пополнения/вывода
        - Fees - размер комиссии в формате 0.16088360GLMR (для пополнения/вывода - не указывается)
    Необязательные поля (колонки):
        - TradeId - id трейда, если отсутствует - будет сформирован автоматически
        - OrderId - id ордера, в ордере может быть несколько трейдов, если отсутствует - приравнивается трейду
        - Portfolio - наименование портфеля, в котором будут проводиться сделки, если отсутствует -
                      берется портфель по-умолчанию для выбранной биржи. Если название указано, но не найдено в
                      базе данных - портфель с тамим названием будет создан.
        - Exchange - наименованеи биржи, на которой был совершен трейд
    :param filename: Путь к файлу в формате csv
    :param exch: Биржа пользователя (объект или название, если название - будет найден объект). Если None - у каждой
                 строки в файле загрузки должен быть указано название биржи в колонке Exchange. Если указанная в файле
                 биржа у пользователя отсутствует - будет выдана ошибка загрузки.
    :param csv_delimeter: Разделитель значений в csv - файле
    :param etc: Смещение (в часах), на которое нужно сдвинуть время чтобы получить время ETC
    :param tg_user_id: Id пользователя Телеграм, который используется если биржа передана по имени
                       или задана в файле загрузки - для поиска объекта в БД
    :param user: объект User, который используется если биржа передана по имени
                       или задана в файле загрузки - для поиска объекта в БД
    """
    # trades = []

    filename_ok = filename
    try:
        # https://dfedorov.spb.ru/pandas/%D0%9E%D0%B1%D0%B7%D0%BE%D1%80%20%D1%82%D0%B8%D0%BF%D0%BE%D0%B2%20%D0%B4%D0%B0%D0%BD%D0%BD%D1%8B%D1%85%20pandas.html?ysclid=l9s4l4j28l335407458
        if len(filename) == 0:
            raise Exception("Передано пустое имя файла")
        if len(csv_delimeter) == 0:
            raise Exception("Необходимо указать разделитель колонок csv - файла")

        if exch is None or type(exch) is str:
            if user is None:
                if len(tg_user_id) > 0:
                    user = TelegramUser.get_django_user(tg_user_id)
                else:
                    raise Exception("Не задан ни tg_user_id ни user, поиск в БД биржи пользователя невозможен")
            elif type(user) is not User:
                raise Exception(f"Аргумент user должен быть строго типа User, передан {type(user)}")
        else:
            user = exch.user

        # В этой точке у нас в любом случае есть user
        # биржа может отсутствовать - тогда должна быть колонка COL_EXCHANGE

        # if exch is not None:
        #     if exch_lib.is_active(exch.name) is False:
        #         raise Exception(f"В настоящее время биржа {exch.name} не активна")
        # if exch is None:
        #     raise Exception("Не передан объект биржи пользователя")

        if csv_delimeter != ",":
            # Предварительно пробегаемся по файлу и заменяем все запятые на точки
            with open(filename, 'r') as fp:
                filename_ok = filename + ".csv"
                with open(filename_ok, 'w') as fp_ok:
                    for n, line in enumerate(fp, 1):
                        line = line.replace(",", ".")
                        fp_ok.write(line)

        try:
            dtypes = {'Date': str,
                      'Pair': str,
                      'Direction': str,
                      'Price': float,
                      'Volume': float,
                      'Fees': str,
                      'TradeId': str,
                      'OrderId': str,
                      'Portfolio': str,
                      'Exchange': str}
            df = pd.read_csv(filepath_or_buffer=filename_ok, sep=csv_delimeter, dtype=dtypes)
        except Exception as ex:
            str_err = f"Предположительно ошибка в формате при чтении файла: {ex}"
            raise Exception(str_err)

        if df is None:
            raise Exception("Вызов pandas.read_csv вернул пустой фрейм")

        # Проверяем наличие нужных столбцов в датафрейме
        if not {COL_DATE, COL_PAIR, COL_DIR, COL_PRICE, COL_VOLUME, COL_COMISS}.issubset(df.columns):
            err_str = f"Файл обязательно должен содержать следующие колонки: {COL_DATE}, {COL_PAIR}, {COL_DIR}, {COL_PRICE}, {COL_VOLUME}, {COL_COMISS}"
            raise Exception(err_str)

        if exch is None:
            if not {COL_EXCHANGE}.issubset(df.columns):
                err_str = f"Поскольку не задана биржа пользователя, с которой ведется загрузка, " \
                          f"файл обязательно должен содержать колонку {COL_EXCHANGE} с указанием " \
                          f"названия биржи для каждого трейда"
                raise Exception(err_str)

        df[COL_DATE] = pd.to_datetime(df[COL_DATE], format=settings.DATETIME_FORMAT_TRADE)
        # df[COL_DATE] = df[COL_DATE].astype('datetime64')
        if df.dtypes[COL_PRICE] is str:
            df[COL_PRICE] = df[COL_PRICE].str.replace(',', '.')
            df[COL_PRICE] = df[COL_PRICE].str.replace(' ', '')
        df[COL_PRICE] = pd.to_numeric(df[COL_PRICE])
        if df.dtypes[COL_VOLUME] is str:
            df[COL_VOLUME] = df[COL_VOLUME].str.replace(',', '.')
            df[COL_VOLUME] = df[COL_VOLUME].str.replace(' ', '')
        df[COL_VOLUME] = pd.to_numeric(df[COL_VOLUME])

        # df[COL_PRICE] = df[COL_PRICE].astype('float64')
        # df[COL_VOLUME] = df[COL_VOLUME].astype('float64')
        # df['Тип'] = df['Тип'].astype('object')
        # df[COL_COMISS] = df[COL_COMISS].astype('str')

        # if COL_TRADE not in df.columns:
        #     # формируем trade_id как Дата+Объем+Цена+Пара+Биржа.id
        #     df[COL_TRADE] = df[COL_DATE].apply(lambda x: x.value)
        #     df[COL_TRADE] = df[COL_TRADE].astype('int64')/10000
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_VOLUME]*10000
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_PRICE]*10000
        #     df[COL_TRADE] = df[COL_TRADE].astype('str')
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_PAIR]
        #     df[COL_TRADE] = df[COL_TRADE]+str(exch.id)
        # if COL_TRADE not in df.columns:
        #     # формируем trade_id как Дата+Объем+Цена+Направление+Пара+Пользователь.id
        #     df[COL_TRADE] = df[COL_DATE].apply(lambda x: x.value)
        #     df[COL_TRADE] = df[COL_TRADE].astype('int64')/10000
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_VOLUME]*10000
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_PRICE].apply(lambda x: 0 if x != x else x*10000)
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_DIR].apply(lambda x: sum(bytearray(str(x).encode('utf-8'))))
        #     df[COL_TRADE] = df[COL_TRADE]+df[COL_PAIR].apply(lambda x: sum(bytearray(str(x).encode('utf-8'))))
        #     df[COL_TRADE] = df[COL_TRADE].astype('str')
        #     df[COL_TRADE] = df[COL_TRADE]+f".{str(user.id)}"

        # print(df.info())
        # print(df)

        # for id, row in df.iterrows():
        #     print(f"{row['Дата']} {row['Пара']} {row['Цена']}")

        df[COL_DATE] = df[COL_DATE].apply(lambda t: t.replace(tzinfo=timezone.utc))
        if etc != 0:
            # формируем смещение, на которое нужно сдвинуть время чтобы получить время ETC
            df[COL_DATE] = df[COL_DATE].apply(lambda t: t + timedelta(hours=-1*etc))

        # Сортировка проводится внутри метода process_datatrame_with_deals
        # df = df.sort_values(by=[COL_DATE], ascending=[True])

        # print(df)
        # print(df.info())

        # Весь датафрейм сохраняем в одной транзакции. При любой ошибке - общий откат.
        with transaction.atomic():
            process_dataframe_with_deals(df, exch, user)

    except Exception as e:
        str_err = f"Ошибка обработки файла со сделками {filename}: {e}"
        raise Exception(str_err)
    finally:
        if filename_ok != filename:
            os.remove(filename_ok)


def load_deals_bybit(filename, exch: UserExchange | None, tg_user_id: str) -> None:
    try:
        if exch is None and tg_user_id != "":
            tguser = TelegramUser.objects.get(telegram_id=tg_user_id)
            exch = UserExchange.objects.filter(user_id=tguser.user_id, name=settings.EXCHANGE_BYBIT).first()
            if exch is None:
                raise Exception(f"У пользователь с telegram_id = {tg_user_id} "
                                f"не зарегистрирована биржа {settings.EXCHANGE_BYBIT}")
        # ================================================================================
        # Файлик находится в директории на один уровень выше
        # Таблица должна быть отсортирована по возрастанию даты совершения сделки
        # ================================================================================
        wb = load_workbook(filename)
        # ================================================================================
        sheet = wb.worksheets[0]
        row = 2
        col = 1

        df = pd.DataFrame()  # columns=[COL_DATE, COL_PAIR, COL_DIR, COL_PRICE, COL_VOLUME, COL_COMISS, COL_ORDER, COL_TRADE])
        while not sheet.cell(row, col).value is None:
            order = {
                COL_DATE: datetime.strptime(sheet.cell(row, 11).value, settings.DATETIME_FORMAT_TRADE).replace(tzinfo=timezone.utc),
                COL_PAIR: str(sheet.cell(row, 2).value),
                COL_DIR: "buy" if sheet.cell(row, 4).value.upper() == "BUY" else "sell",
                COL_PRICE: extract_sum(sheet.cell(row, 6).value),
                COL_VOLUME: extract_sum(sheet.cell(row, 7).value),
                COL_COMISS: str(sheet.cell(row, 8).value),
                COL_ORDER: str(sheet.cell(row, 10).value),
                COL_TRADE: str(sheet.cell(row, 9).value)
            }
            new_df = pd.DataFrame([order])
            df = pd.concat([df, new_df], axis=0, ignore_index=True)
            row += 1

        # Весь датафрейм сохраняем в одной транзакции. При любой ошибке- общий откат.
        with transaction.atomic():
            process_dataframe_with_deals(df, exch, None)
        # df[COL_DATE] = df[COL_DATE].astype('datetime64')
        # df[COL_PRICE] = pd.to_numeric(df[COL_PRICE])
        # df[COL_VOLUME] = pd.to_numeric(df[COL_VOLUME])
    except Exception as e:
        raise Exception(f"Ошибка обработки файла со сделками bybit {filename}: {e}")


def process_dataframe_with_deals(df, exch: UserExchange | None, user: User | None) -> None:
    # Флаг того, что появилась новая торговая пара. В случае его установки в конце метода нужно выдать команду
    # в redis на перезапуск подсистемы stream_quotes чтобы учесть изменение в составе торговых пар
    new_pairs_count = 0

    if exch is None and user is None:
        raise Exception(f"Для работы метода {process_dataframe_with_deals.__name__} необходимо наличие"
                        f"хотя бы одного из параметров: {exch.__name__} или {user.__name__}")

    if exch is not None and user is None:
        user = exch.user

    # Этот словарь нужен, если биржи будут указываться во фрейме с данными, чтобы каждый раз не запрашивать
    # в БД биржу по ее имени и пользователю.
    user_exchanges = {}

    # Сохраняем в столбце первоначальную нумерацию строк для последующий диагностики ошибок
    df[COL_ROWNUM_ORIG] = range(len(df))

    df = df.sort_values(by=[COL_DATE], ascending=[True])
    for idx, row in df.iterrows():
        fee = row[COL_COMISS]
        rownum_orig = row[COL_ROWNUM_ORIG]
        # fee может принимать значение NaN
        # Вообще похоже любое значение из dataframe при отсутствии данных теоретически может быть NaN
        if fee is not None:
            if fee != fee:
                # 1. Проверка на NaN
                fee_value = Decimal(0)
                fee_coin = ""
            elif type(fee) is str and len(fee) > 0:
                # 2. Проверка на str
                fee_value = Decimal(extract_sum(fee))
                fee_coin = extract_coin(fee)
            else:
                fee_value = Decimal(0)
                fee_coin = ""
        else:
            fee_value = Decimal(0)
            fee_coin = ""

        # trade.set_coins_from_tickers(row[COL_PAIR], fee_coin)
        try:
            rec_type = str(row[COL_DIR]).upper()
            if rec_type in ("КУПИТЬ", "BUY"):
                action = "trade"
            elif rec_type in ("ПРОДАТЬ", "SELL"):
                action = "trade"
            elif rec_type in ("ПОПОЛНЕНИЕ", "DEPOSIT", "ПОПОЛНИТЬ"):
                action = WalletTransactionType.DEPOSIT
            elif rec_type in ("ВЫВОД", "WITHDRAWAL", "ВЫВЕСТИ"):
                action = WalletTransactionType.WITHDRAWAL
            else:
                raise Exception(f"Неизвестный тип записи (столбец {COL_DIR}): {str(row[COL_DIR])}")

            # Обрабатываем Portfolio, если указано
            try:
                portfolio = row[COL_PORTFOLIO]
                if portfolio != portfolio:
                    # Проверка на NaN
                    portfolio = None
                elif str(portfolio) != "":
                    pf = UserPortfolio.objects.filter(user_id=user.id, name=portfolio).first()
                    if pf is None:
                        pf = UserPortfolio(user_id=user.id, name=portfolio)
                        pf.save()
                    portfolio = pf
            except KeyError:
                portfolio = None

            # Обрабатываем Exchange, если указано
            exchange = None
            try:
                exch_name = row[COL_EXCHANGE]
                if exch_name != exch_name:
                    # Проверка на NaN
                    exchange = None
                elif str(exch_name) != "":
                    if exch_name in user_exchanges:
                        exchange = user_exchanges[exch_name]
                    else:
                        if portfolio is None:
                            raise Exception(f"Если в строке загрузки указана биржа, должен быть указан и портфель")
                        exchange = UserExchange.objects.filter(user_id=user.id, name=exch_name).first()
                        if exchange is None:
                            exchange = UserExchange(user_id=user.id, name=exch_name, default_portfolio=portfolio)
                            exchange.save()
                        user_exchanges[exch_name] = exchange
            except KeyError:
                exchange = None

            if action == "trade":
                # Обрабатываем и сохраняем трейд
                trade, arr_to_save = trade_logic.process_trade(exchange=exch if exchange is None else exchange,
                                                               portfolio=portfolio,
                                                               coin_pair_symbol=row[COL_PAIR],
                                                               trade_id=row[COL_TRADE],
                                                               trade_time=row[COL_DATE],
                                                               volume=row[COL_VOLUME],
                                                               trade_dir=row[COL_DIR],
                                                               trade_type='',
                                                               rate=row[COL_PRICE],
                                                               fee_value=fee_value,
                                                               fee_coin_symbol=fee_coin,
                                                               source=Source.DATA_LOADER,
                                                               check_trade_id_existance=True,
                                                               save_all=False)
                # Сохраняем ордер в БД со всем проверками
                if trade is not None and trade.volume > 0:
                    save_result = trade_logic.save_trade(arr_to_save, inform_redis_new_pair_if_found=False)
                    new_pairs_count += save_result.new_pairs_count
                else:
                    # Попадаются странные записи с нулевыми суммами трейдов - игнорируем их и пишем в лог
                    str_err = f"Строка {idx + 2} файла (или {idx + 1} фрейма). Нулевая сумма трейда. Пропускаем."
                    logger.warning(str_err)
            else:
                # Обрабатываем и сохраняем транзакцию по кошельку
                volume = Decimal(row[COL_VOLUME])
                if action == WalletTransactionType.WITHDRAWAL:
                    volume *= -1
                WalletTransaction.process_transaction_from_raw(user=user,
                                                               wallet=row[COL_PAIR],
                                                               volume=volume,
                                                               deal=None,
                                                               trade=None,
                                                               source=Source.DATA_LOADER)
        except Exception as ex:
            str_err = f"Строка {rownum_orig+2} файла (строка {idx+1} фрейма после сортировки). {ex}"
            raise Exception(str_err)
    if new_pairs_count > 0:
        redis_server.set_new_pair_flag(True)
        logger.info(f"В ходе загрузки были сформированы новые валютные пары в количестве {new_pairs_count} единиц. "
                    f"Выдан сигнал в redis server.")


def extract_sum(str_value) -> Decimal:
    if str_value.find(' ') > 0:
        # Формат 0.2453 USDT
        res = str_value.split(" ")
        if len(res) == 2:
            return Decimal(res[0])
        else:
            raise Exception(f"Передана неправильная сумма для разбора: {str_value}")
    else:
        # Формат 0.2453USDT
        i = 0
        for c in str_value:
            if c.isdigit() or c == '.':
                i = i+1
            else:
                break
        return Decimal(str_value[:i])


def extract_coin(str_value) -> str:
    if str_value.find(' ') > 0:
        # Формат 0.2453 USDT
        res = str_value.split(" ")
        if len(res) == 2:
            return res[1]
        else:
            raise Exception(f"Передана неправильная сумма для разбора: {str_value}")
    else:
        # Формат 0.2453USDT
        i = 0
        for c in str_value:
            if c.isdigit() or c == '.':
                i = i+1
            else:
                break
        return str_value[i:]


# def save_trades_to_db(trades: list[Trade]):
#     nOrders = len(trades)
#     if (nOrders > 0):
#         for trade in trades:
#             with transaction.atomic(): trade.save()
