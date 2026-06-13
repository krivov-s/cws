# from array import array
from telegram import ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackContext
from django.conf import settings
from core.common.constants import *
from core.common.classes import OrderDir        # OrderType
from core.models import UserExchange
from core.models import UserPortfolio
from core.models import Deal, Trade
from core.models import UserWallet
from locales.ids import Words
from locales import langs
from tgbot.models import TelegramUser
from common_lib import helpers

class MenuItem:
    def __init__(self, name: str, callback):
        self.name: str = name
        self.callback_data = callback


class BotKeyboard:
    def __init__(self, body: [], header: [] = None, footer: [] = None):
        self.header_dim = BotKeyboard._get_dimension_of_array(header)
        if self.header_dim > 1:
            raise Exception("Глубина вложенности массива с заголовком клавиатуры не может быть больше 1")
        self.footer_dim = BotKeyboard._get_dimension_of_array(footer)
        if self.footer_dim > 1:
            raise Exception("Глубина вложенности массива с нижней линией кнопок клавиатуры не может быть больше 1")
        self.body_dim = BotKeyboard._get_dimension_of_array(body)
        if self.body_dim > 2:
            raise Exception("Глубина вложенности основгого массива с кнопками не может быть больше 2")
        self._body = body       # Word | str | MenuItem
        self._header = header   # Word | str | MenuItem
        self._footer = footer   # Word | str | MenuItem
        self._strings = {}
        self._reply_keyboard_markup = {}
        self._inline_keyboard_markup = {}

    def get_strings(self, lang_code: str) -> []:
        """
        Получение списка слов для клавиатуры (кнопок) с переводом на заданный язык
        :param lang_code: код языка ('ru','en')
        :return: массив строк со словами для кнопок (или массив массивов, структура сохраняется)
        """
        def _get_strings(lcode: str, words: []) -> []:
            strings = []
            for word in words:
                tword = type(word)
                if tword is list:
                    # добавляем в массив вложенный массив
                    strings.append(_get_strings(lcode, word))
                elif tword is str:
                    # добавляем в массив строку
                    strings.append(langs.translate(word, lcode))
                elif tword is MenuItem:
                    strings.append(langs.translate(word.name, lcode))
                elif tword is Words:
                    strings.append(langs.translate(word, lcode))
                else:
                    raise Exception(f"При переводе слова для BotKeyboard передан неизвестный тип слова: {tword}")
            return strings

        try:
            return self._strings[lang_code]
        except KeyError:
            header: [] = _get_strings(lang_code, self._header) if self._header is not None else []
            footer: [] = _get_strings(lang_code, self._footer) if self._footer is not None else []
            body: [] = _get_strings(lang_code, self._body) if self._body is not None else []
            strings = []
            if self.header_dim == 1:
                strings.append([header])
            if self.body_dim == 1:
                strings.append(body)
            elif self.body_dim == 2:
                strings += body
            if self.footer_dim == 1:
                strings.append([footer])
            self._strings[lang_code] = strings
            return strings

    def buttons(self, update: Update):   #
        """Формирует (при необходимости, если нет в кэше) и возвращает клавиатуру ReplyKeyboardMarkup
        с кнопками на заданном языке"""
        lang_code: str = update.effective_user.language_code
        try:
            return self._reply_keyboard_markup[lang_code]
        except KeyError:
            markup = ReplyKeyboardMarkup(self.get_strings(lang_code), resize_keyboard=True)
            self._reply_keyboard_markup[lang_code] = markup
            return markup

    def inline(self, update: Update):
        """Формирует (при необходимости, если нет в кэше) и возвращает клавиатуру InlineKeyboardMarkup
        с кнопками на заданном языке"""
        def _get_buttons_array(lcode: str, words: []) -> []:
            buttons = []
            for word in words:
                tword = type(word)
                if tword is list:
                    # добавляем в массив вложенный массив
                    buttons.append(_get_buttons_array(lcode, word))
                else:
                    # добавляем в массив объект слово или простую строку
                    if tword is Words:
                        buttons.append(InlineKeyboardButton(langs.translate(word, lcode), callback_data=word.name))
                    elif tword is str:
                        buttons.append(InlineKeyboardButton(langs.translate(word, lcode), callback_data=word))
                    elif tword is MenuItem:
                        buttons.append(InlineKeyboardButton(langs.translate(word.name, lcode), callback_data=word.callback_data))
                    else:
                        raise Exception(f"Неподдерживаемый тип слова при подготовке меню для бота: {tword}")
            return buttons

        lang_code: str = update.effective_user.language_code
        try:
            return self._inline_keyboard_markup[lang_code]
        except KeyError:
            header: [] = _get_buttons_array(lang_code, self._header) if self._header is not None else []
            footer: [] = _get_buttons_array(lang_code, self._footer) if self._footer is not None else []
            body: [] = _get_buttons_array(lang_code, self._body) if self._body is not None else []
            buttons = []
            if self.header_dim == 1:
                buttons.append(header)
            if self.body_dim == 1:
                buttons += BotKeyboard._group_buttons(body)
            elif self.body_dim == 2:
                buttons += body
            if self.footer_dim == 1:
                buttons.append(footer)
            markup = InlineKeyboardMarkup(buttons)
            self._inline_keyboard_markup[lang_code] = markup
            return markup


    @staticmethod
    def _group_buttons(buttons: [], n_cols = 3) -> []:
        """
        Группировка кнопок. Распределяется на строки, шириной n_cols.
        После обработки уровень вложенности массива увеличивается на 1, поэтому для меню telegram
        должен быть передан линейный одномерный массив.
        :param buttons: массив из кнопок
        :param n_cols: количество колонок в итоговом меню
        :return: массив массивов с кнопками
        """
        menu = []
        n_buttons = len(buttons)
        j = 0
        while j < n_buttons:
            line = []
            end = n_buttons if j + n_cols > n_buttons else j + n_cols
            while j < end:
                line.append(buttons[j])
                j += 1
            menu.append(line)
        return menu

    @staticmethod
    def _get_dimension_of_array(arr) -> int:
        if arr is None or len(arr) == 0:
            return 0
        dim = 1
        child_dim = 0
        for val in arr:
            if type(val) is list:
                tmp = BotKeyboard._get_dimension_of_array(val)
                if tmp > child_dim:
                    child_dim = tmp
        return dim + child_dim

    # @property
    # def all_commands(self) -> []:
    #     """
    #     Линейный список всех переводов слов, находящихся в клавиатуре
    #     (для использования в обработчиках сообщений бота)
    #     :return: одномерный массив строк со словами для кнопок на всех поддерживаемых языках
    #     """
    #     def _get_all_translations(words: []) -> []:
    #         strings = []
    #         for word in words:
    #             if type(word) is list:
    #                 # добавляем в массив вложенный массив
    #                 strings += _get_all_translations(word)
    #             else:
    #                 # добавляем в массив строку
    #                 strings += get_all_translations(word)
    #         return strings
    #
    #     strings =  _get_all_translations(self.words)
    #     # Прогоняем через set чтобы исключить дубликаты
    #     return list(set(strings))


class BotKeyboardDynamic:
    @staticmethod
    async def get_exchanges(update: Update, n_cols: int = 3,
                      add_cancel_button_if_no_data: bool = True):
        body = []
        footer = []
        tg_user_id: int = update.effective_user.id

        qry1 = TelegramUser.objects.filter(telegram_id=tg_user_id).values_list("user_id")
        async for exch in UserExchange.objects.filter(user__in=qry1):
            body.append(MenuItem(exch.name, callback=exch.id))

        if add_cancel_button_if_no_data is True or len(body) != 0:
            footer.append(Words.CANCEL)
        else:
            body = BotKeyboard._group_buttons(body, n_cols)

        return BotKeyboard(body, footer=footer)

    @staticmethod
    async def get_portfolios(update: Update,
                            n_cols:int = 3,
                            add_cancel_button_if_no_data: bool = True):
        """
        Возвращает клавиатуру с именами портфелей для пользователя Telegram.
        Cancel добавляется вниз меню в любом случае если есть хоть один портфель или,
        если портфелей нет - при установленном флаге add_cancel_button_if_no_data
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: BotKeyboard
        """
        body = []
        footer = []
        telegram_user_id: int = update.effective_user.id
        qry1 = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
        async for port in UserPortfolio.objects.filter(user__in=qry1):
            body.append(MenuItem(port.name, callback=port.id))
        if add_cancel_button_if_no_data is True or len(body) != 0:
            footer.append(Words.CANCEL)
        else:
            body = BotKeyboard._group_buttons(body, n_cols)
        return BotKeyboard(body, footer=footer)

    @staticmethod
    async def get_coins(update: Update,
                        context: CallbackContext,
                        n_cols:int = 3,
                        add_cancel_button_if_no_data: bool = True):
        """
        Возвращает клавиатуру с именами монет для пользователя Telegram.
        Предполагается, что в context.user_data есть следующие параметры:
        'interval' - месяц, день, год, неделя
        'date_1' - дата начала периода
        'date_2' - дата окончания периода
        Cancel добавляется вниз меню в любом случае если есть хоть одна монета или,
        если монет нет - при установленном флаге add_cancel_button_if_no_data
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: BotKeyboard
        """
        body = []
        footer = []
        telegram_user_id: int = update.effective_user.id
        date_1, date_2 = helpers.extract_dates(context.user_data['interval'],
                                               context.user_data['date_1'],
                                               context.user_data['date_2'])
        qry1 = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
        async for ticker in Trade.objects.select_related('deal', 'deal__coin_pair',
                                                         'deal__coin_pair__coin_base')\
                                         .filter(exchange__user__in=qry1)\
                                         .filter(trade_time__gte=date_1, trade_time__lte=date_2)\
                                         .values_list('deal__coin_pair__coin_base__ticker',
                                                      'deal__coin_pair__coin_base_id') \
                                         .distinct() \
                                         .order_by('deal__coin_pair__coin_base__ticker'):
            body.append(MenuItem(ticker[0], callback=ticker[1]))
        #
        # async for ticker in Deal.objects\
        #                       .select_related('coin_pair', 'coin_pair__coin_base')\
        #                       .filter(portfolio__user_id__in=qry1, )\
        #                       .values_list('coin_pair__coin_base__ticker', 'coin_pair__coin_base_id')\
        #                       .distinct()\
        #                       .order_by('coin_pair__coin_base__ticker'):
        #    body.append(MenuItem(ticker[0], callback=ticker[1]))
        if add_cancel_button_if_no_data is True or len(body) != 0:
            footer.append(Words.CANCEL)
        else:
            body = BotKeyboard._group_buttons(body, n_cols)
        return BotKeyboard(body, footer=footer)

    @staticmethod
    async def get_deals(portfolio_id: int,
                        n_cols:int = 3,
                        add_cancel_button_if_no_data: bool = True):
        body = []
        footer = []
        deals = Deal.objects.select_related('coin_pair',
                                            'coin_pair__coin_base',
                                            'coin_pair__coin_quote') \
                            .filter(portfolio_id=portfolio_id, active=True) \
                            .order_by('coin_pair__coin_base__ticker')
        async for deal in deals:
            # if deal.sum_current >= settings.MIN_POSITION_VOLUME:
            body.append(MenuItem(deal.coin_pair.symbol, callback=deal.id))

        if add_cancel_button_if_no_data is True or len(body) != 0:
            footer.append(Words.CANCEL)
        else:
            body = BotKeyboard._group_buttons(body, n_cols)
        return BotKeyboard(body, footer=footer)

    @staticmethod
    def get_intervals_coins(intervals: bool, coins: bool):
        intervals_line = [[Words.DAY, Words.WEEK, Words.MONTH],
                          [Words.YEAR, Words.DATES, Words.TOTAL]]
        coins_line = [Words.SET_COIN, Words.ALL_COINS]
        cancel_line = [Words.CANCEL]
        arr_lines = []
        if intervals:
            arr_lines += intervals_line
        if coins:
            arr_lines.append(coins_line)

        kb = BotKeyboard(arr_lines, footer=cancel_line)
        return kb

    @staticmethod
    async def get_deal_portfolios_for_wallet(wallet: UserWallet, n_cols: int = 3,
                                       add_cancel_button_if_no_data: bool = True):
        """Строит меню со списком портфелей, в которых есть монета заданного кошелька.
        ВАЖНО!!! В callback_data устанавливает deal.id, чтобы при выборе портфеля получить id сделки,
        в которой данная монета задействована."""
        body = []
        footer = []
        deals = Deal.objects.select_related('portfolio').filter(coin_pair__coin_base_id=wallet.coin_id,
                                                                portfolio__user_id=wallet.user_id,
                                                                active=True)
        async for deal in deals:
            body.append(MenuItem(deal.portfolio.name, callback=deal.id))

        if add_cancel_button_if_no_data is True or len(body) != 0:
            footer.append(Words.CANCEL)
        else:
            body = BotKeyboard._group_buttons(body, n_cols)

        return BotKeyboard(body, footer=footer)

# region Новые клавиатуры

root_new_user = BotKeyboard([[Words.DO_REGISTER], [Words.BYE]])
root_payment = BotKeyboard([[Words.DO_PAYMENT], [Words.BYE]])
root = BotKeyboard([[Words.POSITIONS, Words.PNL, Words.REPORTS],
                    [Words.MANAGE_POSITIONS, Words.MANAGE_DEPOSIT, Words.SETTINGS]])
cancel = BotKeyboard([[Words.CANCEL]])
reports = BotKeyboard([[Words.PORTFOLIO, Words.REPORT_DEALS, Words.REPORT_DEPO], [Words.CANCEL]])
pnl_step1 = BotKeyboard([[Words.PORTFOLIO, Words.COIN, Words.ALL_COINS]], footer=[Words.CANCEL])
intervals = BotKeyboard([[Words.DAY, Words.WEEK, Words.MONTH],
                      [Words.YEAR, Words.DATES, Words.TOTAL]], footer=[Words.CANCEL])
settings_l1 = BotKeyboard([[Words.EXCHANGES, Words.PORTFOLIOS],
                           [Words.LOAD_TRADES, Words.REPORT_CONFIG],
                           [Words.ROOT_MENU]])
crud_inline = BotKeyboard([[Words.ADD, Words.MOD, Words.DEL]],
                          footer=[Words.CANCEL])
system_exchanges_inline = BotKeyboard([[text for text in settings.SUPPORTED_EXCHANGES.keys()]],
                                      footer=[Words.CANCEL])
yes_no = BotKeyboard([[Words.YES], [Words.NO]])

file_formats_and_cancel_inline = BotKeyboard(
    [[Words.FILE_FORMAT_GENERAL, Words.FILE_FORMAT_BYBIT]],
    footer=[Words.CANCEL])
# endregion

# region ========== Стандартные клавиатуры ==========
kb_cancel = ReplyKeyboardMarkup([[CANCEL]], resize_keyboard=True)
kb_root_new_user = ReplyKeyboardMarkup([[DO_REGISTER], [SAY_BYE]], resize_keyboard=True)
kb_root = ReplyKeyboardMarkup([[POSITIONS, PNL, REPORTS], [MAN_POSITIONS, MAN_DEPOSIT, SETTINGS]], resize_keyboard=True)
kb_settings_l1 = ReplyKeyboardMarkup([[EXCHANGES, PORTFOLIOS],
                                      [LOAD_TRADES, REPORT_CONFIG],
                                      [ROOT_MENU]],
                                     resize_keyboard=True)

kb_man_positions = ReplyKeyboardMarkup([[ADD_POSITION, MOD_POSITION, DEL_POSITION],
                                        [MOVE_WHOLE_POSITION, MOVE_PART_POSITION, ROOT_MENU]], resize_keyboard=True)
# kb_settings_l1 = ReplyKeyboardMarkup([[ADD_USER_EXCHANGE, MOD_USER_EXCHANGE],
#                                       [DEL_USER_EXCHANGE, LOAD_TRADES],
#                                       [REPORT_CONFIG, ROOT_MENU]],
#                                      resize_keyboard=True)
# kb_reports = ReplyKeyboardMarkup([[ADD_USER_EXCHANGE, MOD_USER_EXCHANGE, DEL_USER_EXCHANGE]], resize_keyboard=True)
kb_exchanges = ReplyKeyboardMarkup([tuple(settings.SUPPORTED_EXCHANGES.keys())], resize_keyboard=True)
kb_exchanges_and_cancel = ReplyKeyboardMarkup([tuple(settings.SUPPORTED_EXCHANGES.keys()), [CANCEL]], resize_keyboard=True)
kb_yes_no = ReplyKeyboardMarkup([[YES], [NO]], resize_keyboard=True)
kb_file_formats_and_cancel = ReplyKeyboardMarkup([[FILE_FORMAT_GENERAL, FILE_FORMAT_BYBIT], [CANCEL]], resize_keyboard=True)
kb_man_deposit = ReplyKeyboardMarkup([[DO_DEPOSIT, DO_WITHDRAWAL, ROOT_MENU]], resize_keyboard=True)
# endregion


# region ========== Inline - клавиатуры ==========
kb_crud_inline = InlineKeyboardMarkup([
    [InlineKeyboardButton(ADD, callback_data=ADD),
     InlineKeyboardButton(MOD, callback_data=MOD),
     InlineKeyboardButton(DEL, callback_data=DEL)],
    [InlineKeyboardButton(CANCEL, callback_data=CANCEL)]
])
kb_yes_no_inline = InlineKeyboardMarkup([
    [InlineKeyboardButton(YES, callback_data=YES),
     InlineKeyboardButton(NO, callback_data=NO)]
])
kb_cancel_inline = InlineKeyboardMarkup([[InlineKeyboardButton(NO, callback_data=CANCEL)]])
kb_rep_inline = InlineKeyboardMarkup([
        [InlineKeyboardButton(REPORT_PORTFOLIO, callback_data=REPORT_PORTFOLIO),
         InlineKeyboardButton(REPORT_DEALS, callback_data=REPORT_DEALS),
         InlineKeyboardButton(REPORT_DEPO, callback_data=REPORT_DEPO)],
        [InlineKeyboardButton(CANCEL, callback_data=CANCEL)]
    ])
kb_system_exchanges_inline = InlineKeyboardMarkup([
        [InlineKeyboardButton(text, callback_data=text) for text in settings.SUPPORTED_EXCHANGES.keys()],
        [InlineKeyboardButton(CANCEL, callback_data=CANCEL)]
    ])
kb_exchange_portfolio_cancel_inline = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(UserExchange._meta.verbose_name,
                                 callback_data=UserExchange.__name__),
            InlineKeyboardButton(UserPortfolio._meta.verbose_name,
                                 callback_data=UserPortfolio.__name__),
        ],
        [InlineKeyboardButton(CANCEL, callback_data=CANCEL)]
    ])
kb_file_formats_and_cancel_inline = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(FILE_FORMAT_GENERAL, callback_data=FILE_FORMAT_GENERAL),
            InlineKeyboardButton(FILE_FORMAT_BYBIT, callback_data=FILE_FORMAT_BYBIT)
        ],
        [
            InlineKeyboardButton(CANCEL, callback_data=CANCEL)
        ]
    ])
kb_man_actions_with_position_inline = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(MOD_POSITION_ADD_TRADE, callback_data=MOD_POSITION_ADD_TRADE),
            InlineKeyboardButton(MOD_POSITION_DEL_TRADE, callback_data=MOD_POSITION_DEL_TRADE),
            InlineKeyboardButton(MOD_POSITION_SET_COMMENT, callback_data=MOD_POSITION_SET_COMMENT)
        ],
        [
            InlineKeyboardButton(CANCEL, callback_data=CANCEL)
        ]
    ])
kb_buy_sell_inline = InlineKeyboardMarkup([
        [InlineKeyboardButton(OrderDir.BUY_VERB, callback_data=OrderDir.BUY),
         InlineKeyboardButton(OrderDir.SELL_VERB, callback_data=OrderDir.SELL)],
        [InlineKeyboardButton(CANCEL, callback_data=CANCEL)]
    ])


def get_intervals_coins_inline_kb(intervals_: bool, coins: bool) -> InlineKeyboardMarkup:
    intervals_line_1 = [
        InlineKeyboardButton(DAY, callback_data=DAY),
        InlineKeyboardButton(WEEK, callback_data=WEEK),
        InlineKeyboardButton(MONTH, callback_data=MONTH)
    ]
    intervals_line_2 = [
        InlineKeyboardButton(YEAR, callback_data=YEAR),
        InlineKeyboardButton(DATES, callback_data=DATES),
        InlineKeyboardButton(TOTAL, callback_data=TOTAL)
    ]
    coins_line = [
        InlineKeyboardButton(SET_COIN, callback_data=SET_COIN),
        InlineKeyboardButton(ALL_COINS, callback_data=ALL_COINS)
    ]
    cancel_line = [
        InlineKeyboardButton(CANCEL, callback_data=CANCEL),
    ]
    arr_lines = []
    if intervals_:
        arr_lines.append(intervals_line_1)
        arr_lines.append(intervals_line_2)
    if coins:
        arr_lines.append(coins_line)

    arr_lines.append(cancel_line)
    return InlineKeyboardMarkup(arr_lines)

# endregion


# def get_deals_for_coin_inline_kb(coin_id: int, n_cols: int = 3) -> InlineKeyboardMarkup | None:
#     deals = Deal.objects.select_related('coin_pair', 'coin_pair__coin_base', 'coin_pair__coin_quote')\
#                 .filter(coin_pair__coin_base_id=coin_id, active=True)
#     button_list = [InlineKeyboardButton(deal.coin_pair.symbol, callback_data=deal.id) for deal in deals]
#     menu = build_menu(button_list, n_cols=n_cols,
#                       footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)])
#     return InlineKeyboardMarkup(menu)


# def get_coins_inline_kb(coins: [], n_cols: int = 3, add_all_positions_button: bool = True) -> InlineKeyboardMarkup:
#     coins.sort()
#     button_list = [InlineKeyboardButton(coin, callback_data=coin) for coin in coins]
#     # сборка клавиатуры из кнопок `KeyboardButton`
#     if add_all_positions_button is True:
#         menu = build_menu(button_list, n_cols=n_cols,
#                           footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)],
#                           header_buttons=[InlineKeyboardButton(ALL_POSITIONS, callback_data=ALL_POSITIONS)])
#         inline_markup = InlineKeyboardMarkup(menu)
#     else:
#         menu = build_menu(button_list, n_cols=n_cols,
#                           footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)])
#         inline_markup = InlineKeyboardMarkup(menu)
#     return inline_markup


# def get_portfolios_inline_kb(tg_user_id: int, n_cols: int = 3, add_cancel_button_if_no_portfolios: bool = True) -> InlineKeyboardMarkup | None:
#     user_portfolios = UserPortfolio.get_portfolios_for_tguser(telegram_user_id=tg_user_id)
#     button_list = [InlineKeyboardButton(port.name, callback_data=port.id) for port in user_portfolios]
#     if len(button_list) == 0:
#         if add_cancel_button_if_no_portfolios is False:
#             return None
#         else:
#             return InlineKeyboardMarkup(build_menu([],
#                                                    n_cols=n_cols,
#                                                    footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))
#     else:
#         return InlineKeyboardMarkup(build_menu(button_list,
#                                                n_cols=n_cols,
#                                                footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))


# def get_deal_portfolios_inline_for_wallet_kb(wallet: UserWallet, n_cols: int = 3, add_cancel_button_if_no_portfolios: bool = True) -> InlineKeyboardMarkup | None:
#     deals = Deal.objects.select_related('portfolio').filter(coin_pair__coin_base_id=wallet.coin_id,
#                                                             portfolio__user_id=wallet.user_id,
#                                                             active=True)
#     button_list = [InlineKeyboardButton(deal.portfolio.name, callback_data=deal.id) for deal in deals]
#     if len(button_list) == 0:
#         if add_cancel_button_if_no_portfolios is False:
#             return None
#         else:
#             return InlineKeyboardMarkup(build_menu([],
#                                                    n_cols=n_cols,
#                                                    footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))
#     else:
#         return InlineKeyboardMarkup(build_menu(button_list,
#                                                n_cols=n_cols,
#                                                footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))


# def get_deals_inline_kb(portfolio_id: int, n_cols: int = 3) -> InlineKeyboardMarkup | None:
#     deals = Deal.objects.select_related('coin_pair', 'coin_pair__coin_base', 'coin_pair__coin_quote')\
#                 .filter(portfolio_id=portfolio_id, active=True)
#     button_list = [InlineKeyboardButton(deal.coin_pair.symbol, callback_data=deal.id) for deal in deals]
#     menu = build_menu(button_list, n_cols=n_cols,
#                       footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)])
#     return InlineKeyboardMarkup(menu)


# def get_exchanges_inline_kb(tg_user_id: int, n_cols: int = 3, add_cancel_button_if_no_exchanges: bool = True) -> InlineKeyboardMarkup | None:
#     user_exchanges = UserExchange.get_exchanges_for_tguser(telegram_user_id=tg_user_id)
#     button_list = [InlineKeyboardButton(exch.name, callback_data=exch.id) for exch in user_exchanges]
#     if len(button_list) == 0:
#         if add_cancel_button_if_no_exchanges is False:
#             return None
#         else:
#             return InlineKeyboardMarkup(build_menu([],
#                                                    n_cols=n_cols,
#                                                    footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))
#     else:
#         return InlineKeyboardMarkup(build_menu(button_list,
#                                                n_cols=n_cols,
#                                                footer_buttons=[InlineKeyboardButton(CANCEL, callback_data=CANCEL)]))

# region ==================== Универсальные методы =====================
# def build_menu(buttons, n_cols, header_buttons=None, footer_buttons=None) -> []:
#     """
#     Динамическое построение меню из кнопок. Распределяется на строки, шириной n_cols.
#     header_buttons - добавляются в первую (верхнюю) линию
#     footer_buttons - добавляются в последнюю (нижнюю) линию
#     :param buttons: массив из кнопок
#     :param n_cols: количество колонок в итоговом меню
#     :param header_buttons: верхняя строка кнопок
#     :param footer_buttons: нижняя строка кнопок
#     :return: массив массивов с кнопками
#     """
#     menu = []
#     n_buttons = len(buttons)
#     j = 0
#     while j < n_buttons:
#         line = []
#         end = n_buttons if j + n_cols > n_buttons else j + n_cols
#         while j < end:
#             line.append(buttons[j])
#             j += 1
#         menu.append(line)
#     if header_buttons is not None:
#         menu.insert(0, header_buttons)
#     if footer_buttons is not None:
#         menu.append(footer_buttons)
#     return menu
# endregion
