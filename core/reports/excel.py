import shutil
from django.conf import settings
import openpyxl
import pandas as pd
from copy import copy
import uuid
import core.reports.helpers as helpers
# datetime используется внутри формул в Excel (внутри шаблона)
# TODO: прописать обработку внутри шаблона секции import, для нестандартных каких-нибудь импортов на будущее
import datetime

import logging
logger = logging.getLogger(__name__)

# from core.models import Deal
# from core.models import Trade
# from core.models import CoinPair
# from tgbot.models import TelegramUser

# import os
# import tempfile

EXCEL_TEMPLATES_PATH = settings.REPORT_TEMPLATES_PATH.joinpath('excel')


def portfolio(user_id: int) -> str:
    df = helpers.build_df_deals(user_id)
    if len(df) == 0:
        return ""

    df = df.loc[df['current_sum'] > settings.MIN_POSITION_VOLUME]
    df = df.sort_values(by=['portfolio_name', 'current_sum'], ascending=[True, False])

    # Вставляем в начало свод по портфелям
    # df_portfolio = helpers.build_df_portfolios(user_id)
    # df_portfolio = df_portfolio.sort_index(ascending=False)  # sorting by index
    # for index, row in df_portfolio.iterrows():
    #     df.loc[-1] = ['','',
    #                   index,'','','','','','',
    #                   row['sum_open'],'','','','',
    #                   row['current_sum'],
    #                   row['current_pnl_val'],
    #                   round(row['current_pnl_prc'],settings.DIGITS_IN_PRC)]
    #     df.index = df.index + 1  # shifting index
    # df = df.sort_index(ascending=True)  # sorting by index
    # df = df.sort_values(by=['portfolio_name', 'current_sum'], ascending=[True, False])

    path_to_template = settings.REPORT_TEMPLATES_PATH.joinpath("excel").joinpath("portfolio.xlsx")
    rep_file_name = do_excel(df, path_to_template)

    return rep_file_name


def trades(user_id: int, coin: str, date_1: datetime, date_2: datetime) -> str:
    df = helpers.build_df_trades(user_id, coin, date_1, date_2)
    if len(df) == 0:
        return ""
    # df = df.loc[df['current_sum'] > settings.MIN_POSITION_VOLUME]
    # df = df.sort_values(by=['exchange_name', 'current_sum'], ascending=[True, False])
    path_to_template = settings.REPORT_TEMPLATES_PATH.joinpath("excel").joinpath("trades.xlsx")
    report_params = {'date_1': date_1, 'date_2': date_2, 'coin': coin}
    rep_file_name = do_excel(df, path_to_template, report_params=report_params)

    return rep_file_name


# region ================= Универсальные методы для подготовки отчетов Excel на базе pandas Dataframe =================
def do_excel(df, path_to_template, path_to_report="", report_params=None):
    """
    Процедура формирования отчета excel на основании шаблона (образца файла excel)
    :param df: pandas dataframe - источник данных
    :param path_to_template: путь к шаблону отчета - файлу xlsx;
    :param path_to_report: путь к готовому отчету, если не указан - будет  сформирован во временной папке.
    :param report_params: параметры отчета, которые могут быть использованы при вычислении шабNoneна
    :return:
    """
    '''
    Возможный алгоритм работы:
    1. Зачитать шаблон целиком в pandas
       Там получить кол-во строк и столбцов
    2. Создать новый чистый файл или скопировать шаблон
    3. Создать отчет
    4. Цикл по шаблону, кол-во столбцов - как в шаблоне в pandas
    5. Копирование строки с форматами и формулами из шаблона в отчет с прогоном через eval
    '''

    if path_to_template == "":
        raise Exception("Не задан файл с шаблоном отчета")

    if path_to_report == "":
        p1 = settings.TMP_PATH.joinpath(uuid.uuid4().hex)
        path_to_report = str(p1) + ".xlsx"
        # path_to_report = os.path.join(tempfile.mkdtemp()) + next(tempfile._get_candidate_names()) + ".xlsx"

    if report_params is None:
        report_params = {}

    # 1. Определяем кол-во строк и столбцов в шаблоне
    xl_tmpl = pd.ExcelFile(path_to_template)
    df_tmp = xl_tmpl.parse(xl_tmpl.sheet_names[0])
    dimensions = df_tmp.shape
    max_row_tmpl = dimensions[0]
    max_col_tmpl = dimensions[1]
    xl_tmpl.close()

    # 2. Открываем шаблон как excel-файл
    wb_tmpl = openpyxl.load_workbook(path_to_template)
    sh_tmpl = wb_tmpl.worksheets[0]
    # print(f"{sh_tmpl.min_column} - {sh_tmpl.max_column}, {sh_tmpl.min_row} - {sh_tmpl.max_row}")

    # 3. Создаем excel-файл отчета
    shutil.copy(path_to_template, path_to_report)
    # wb_rep = openpyxl.Workbook()
    wb_rep = openpyxl.load_workbook(path_to_report)
    sh_rep = wb_rep.worksheets[0]

    # 4. Цикл по шаблону
    row_rep = 0
    for row_tmpl in range(1, max_row_tmpl + 1, 1):
        # Отдельный счетчик строк в итоговом отчете - он может меняться при обработке секции details
        row_rep += 1
        # Первый столбец служебный - в нем содержится тип строки
        rowtype = str(sh_tmpl.cell(row=row_tmpl, column=1).value).lower()

        if rowtype == "detail":
            # цикл по df, копируем и вставляем строки, значение прогоняем через eval
            # нужно только определить, где стоит формула excel - там ничего делать не нужно
            # sh_rep.insert_rows(row)
            rows_added = excel_process_details_section(sh_tmpl, sh_rep, row_tmpl, max_col_tmpl, row_rep, df)  # , wb_rep, path_to_report)
            # Если не добавилось ни одной строки - зачищаем строку шаблона
            if rows_added == 0:
                for col_tmp in range(2, max_col_tmpl + 1, 1):
                    sh_rep.cell(row=row_rep, column=col_tmp).value = None
            else:
                row_rep += (rows_added - 1)
        elif rowtype == "stop":
            # завершение отчета
            break
        else:
            # Цикл по колонкам в текущей строке
            for col_tmpl in range(2, max_col_tmpl + 1, 1):
                cell_src = sh_tmpl.cell(row=row_tmpl, column=col_tmpl)
                if cell_src.value is not None and str(cell_src.value) != "":
                    cell_dst = sh_rep.cell(row=row_rep, column=col_tmpl)
                    copy_cell(cell_src, cell_dst)
                    if rowtype == "expr" and cell_dst.value[0] != "=":
                        # обрабатываем ячейки в строке с помощью eval
                        try:
                            cell_dst.value = eval(cell_dst.value)
                        except Exception as ex:
                            str_err = f"Ошибка вычисления ячейки ({row_rep},{col_tmpl}) => {cell_dst.value}"
                            logger.error(str_err, exc_info=True)


    wb_rep.save(path_to_report)
    wb_rep.close()
    wb_tmpl.close()

    return path_to_report


def copy_cell(cell_src, cell_dst):
    cell_dst.value = cell_src.value
    if cell_src.has_style:
        cell_dst.font = copy(cell_src.font)
        cell_dst.border = copy(cell_src.border)
        cell_dst.fill = copy(cell_src.fill)
        cell_dst.number_format = copy(cell_src.number_format)
        cell_dst.protection = copy(cell_src.protection)
        cell_dst.alignment = copy(cell_src.alignment)
        # todo: разобраться как копировать объединенные ячейки, с сохранением объединения!!!


def excel_process_details_section(sh_tmpl, sh_rep, row_tmpl, max_col_tmpl, row_rep, df):  # , wb_rep, path_to_report):
    rows_added = 0
    # Открываем цикл по всем записям в dataframe
    for idx, row in df.iterrows():  # idx и row здесь убирать нельзя!!! они используются в шаблоне отчета!!!
        # Цикл по всем столбцам строки отчета
        for col_tmpl in range(2, max_col_tmpl + 1, 1):
            cell_src = sh_tmpl.cell(row=row_tmpl, column=col_tmpl)
            if cell_src.value is not None and str(cell_src.value) != "":
                cell_dst = sh_rep.cell(row=row_rep, column=col_tmpl)
                copy_cell(cell_src, cell_dst)
                if str(cell_dst.value)[0] != '=':
                    cell_dst.value = eval(cell_dst.value)
                else:
                    # TODO: А здесь нужно обработать формулу и изменить номер строки в формуле
                    pass
        # добавляем новую строку в файл отчета
        row_rep += 1
        sh_rep.insert_rows(row_rep)
        # if settings.DEBUG is True and wb_rep is not None:
        #     wb_rep.save(path_to_report)
        rows_added += 1
    # Удаляем последнюю добавленную строку
    if rows_added > 0:
        sh_rep.delete_rows(row_rep)
        # if settings.DEBUG is True and wb_rep is not None:
        #     wb_rep.save(path_to_report)
    # if rows_added == 1:
    #     rows_added = 0

        # insert_rows(row_rep)
    return rows_added
# endregion
