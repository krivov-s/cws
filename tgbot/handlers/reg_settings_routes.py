from telegram.ext import ConversationHandler
import core.common.constants as constants
import tgbot.bot_keyboards as keyboards
from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL


ROUTE_PORTFOLIO_ADD = {
    "start": {
        "next_state": {
            "send_message": Words.PORT_CREATE_NEW,
            "handler_name": "enter_name",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_name": {
        "next_state": {
            "send_message": Words.PORT_CREATE_SUCCESS,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTE_PORTFOLIO_MOD = {
    "start": {
        "next_state": {
            "send_message": Words.PORT_MOD_CHOOSE,
            "handler_name": "choose_portfolio",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_portfolio": {
        "next_state": {
            "send_message": Words.PORT_MOD_NEW,
            "handler_name": "enter_name",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_name": {
        "next_state": {
            "send_message": Words.PORT_MOD_SUCCESS,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
}

ROUTE_PORTFOLIO_DEL = {
    "start": {
        "next_state": {
            "send_message": Words.PORT_DEL_CHOOSE,
            "handler_name": "choose_portfolio",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_portfolio": {
        "next_state": {
            "send_message": Words.PORT_DEL_SURE,
            "handler_name": "choose_confirm_del",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.inline(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_confirm_del": {
        "next_state": {
            "send_message": Words.PORT_DEL_SUCCESS,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTE_EXCHANGE_ADD = {
    "start": {
        "next_state": {
            "send_message": Words.CHOOSE_EXCHANGE, #Words.CHOOSE_EXCHANGE
            "handler_name": "choose_system_exchange",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.system_exchanges_inline.inline(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_system_exchange": {
        "next_state": {
            "send_message": Words.APIKEY,
            "handler_name": "enter_api_key",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_api_key": {
        "next_state": {
            "send_message": Words.SECKEY,
            "handler_name": "enter_sec_key",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_sec_key": {
        "next_state": {
            "send_message": Words.EXCH_ENTER_PASSWORD,
            "handler_name": "enter_password",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_password": {
        "next_state": {
            "send_message": Words.CHOOSE_DEFAULT_PORTFOLIO,
            "handler_name": "choose_default_portfolio",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": "Сообщение об автоматическом создании портфеля должно быть создано динамически",
            "handler_name": "enter_confirm_reg_keys",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.buttons(update)"},
        "error": {
            "send_message": Words.EXCH_CREATE_ERROR,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_default_portfolio": {
        "next_state": {
            "send_message": "Сообщение с введенными параметрами для подтверждения должно быть создано динамически",
            "handler_name": "enter_confirm_reg_keys",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": Words.EXCH_CREATE_ERROR,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_confirm_reg_keys": {
        "next_state": {
            "send_message": Words.EXCH_CREATE_SUCCESS,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTE_EXCHANGE_MOD = {
    "start": {
        "next_state": {
            "send_message": Words.EXCH_MOD_CHOOSE,
            "handler_name": "choose_exchange",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_exchanges(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_exchanges_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_exchange": {
        "next_state": {
            "send_message": Words.APIKEY,
            "handler_name": "enter_api_key",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_api_key": {
        "next_state": {
            "send_message": Words.SECKEY,
            "handler_name": "enter_sec_key",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_sec_key": {
        "next_state": {
            "send_message": Words.EXCH_ENTER_PASSWORD,
            "handler_name": "enter_password",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_password": {
        "next_state": {
            "send_message": "Выберите портфель по-умолчанию для создаваемой биржи",
            "handler_name": "choose_default_portfolio",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": "Сообщение об автоматическом создании портфеля должно быть создано динамически",
            "handler_name": "enter_confirm_reg_keys",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "Ошибка создания биржи для пользователя.",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_default_portfolio": {
        "next_state": {
            "send_message": "Сообщение с введенными параметрами для подтверждения должно быть создано динамически",
            "handler_name": "enter_confirm_reg_keys",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": Words.EXCH_CREATE_ERROR,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "enter_confirm_reg_keys": {
        "next_state": {
            "send_message": Words.EXCH_CREATE_SUCCESS,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTE_EXCHANGE_DEL = {
    "start": {
        "next_state": {
            "send_message": "Выберите биржу для удаления",
            "handler_name": "choose_exchange",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_exchanges(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_exchanges_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_exchange": {
        "next_state": {
            "send_message": Words.EXCH_DEL_SURE,
            "handler_name": "choose_confirm_del",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_confirm_del": {
        "next_state": {
            "send_message": Words.EXCH_DEL_SUCCES,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTE_LOAD_TRADES = {
    # "start": {
    #     "next_state": {
    #         "send_message": "Выберите биржу для загрузки сделок",
    #         "handler_name": "choose_exchange",
    #         "reply_markup_type": "exec",
    #         "reply_markup_val": "return await sync_to_async(keyboards.get_exchanges_inline_kb)(update.effective_user.id)"},
    #     "cancel": {
    #         "send_message": "Отмена",
    #         "handler_name": ConversationHandler.END,
    #         "reply_markup_type": "const",
    #         "reply_markup_val": keyboards.kb_settings_l1},
    #     "error": {
    #         "send_message": "",
    #         "handler_name": ConversationHandler.END,
    #         "reply_markup_type": "const",
    #         "reply_markup_val": keyboards.kb_settings_l1}},
    "start": {
        "next_state": {
            "send_message": Words.LOAD_TRADES_FORMAT,
            "handler_name": "choose_file_format",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.file_formats_and_cancel_inline.inline(update)"},
        "cancel": {
            "send_message": Words.DOWNLOAD_CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "choose_file_format": {
        "next_state": {
            "send_message": Words.DOWNLOAD_CHOOSE,
            "handler_name": "upload_file",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "upload_file": {
        "next_state": {
            "send_message": Words.DOWNLOAD_START,
            "handler_name": "load_trades",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.yes_no.buttons(update)"},
        "cancel": {
            "send_message": Words.CANCEL,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": "",
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}},
    "load_trades": {
        "next_state": {
            "send_message": Words.DOWNLOAD_COMPLETE,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
        "cancel": {
            "send_message": Words.DOWNLOAD_NOT_AUTH,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val":  "return keyboards.settings_l1.buttons(update)"},
        "error": {
            "send_message": Words.DOWNLOAD_ERROR,
            "handler_name": ConversationHandler.END,
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.settings_l1.buttons(update)"}}
    }

ROUTES = {}
add_exch = {Words.ADD.name: ROUTE_EXCHANGE_ADD}
mod_exch = {Words.MOD.name: ROUTE_EXCHANGE_MOD}
del_exch = {Words.DEL.name: ROUTE_EXCHANGE_DEL}
add_port = {Words.ADD.name: ROUTE_PORTFOLIO_ADD}
mod_port = {Words.MOD.name: ROUTE_PORTFOLIO_MOD}
del_port = {Words.DEL.name: ROUTE_PORTFOLIO_DEL}
cancel_port = {Words.CANCEL.name: ROUTE_PORTFOLIO_ADD}
cancel_exch = {Words.CANCEL.name: ROUTE_EXCHANGE_ADD}
"""
Варианты для переводов операций - в целом не нужны, но если вдруг мы перескочим
с inline-меню на обычные кнопки, тогда в сообщениях пойдут уже локализованные слова
"""
for op_add in _T_ALL(Words.ADD):
    add_exch[op_add] = ROUTE_EXCHANGE_ADD
    add_port[op_add] = ROUTE_PORTFOLIO_ADD
for op_mod in _T_ALL(Words.MOD):
    mod_exch[op_mod] = ROUTE_EXCHANGE_MOD
    mod_port[op_mod] = ROUTE_PORTFOLIO_MOD
for op_del in _T_ALL(Words.DEL):
    del_exch[op_del] = ROUTE_EXCHANGE_DEL
    del_port[op_del] = ROUTE_PORTFOLIO_DEL
for op_cancel in _T_ALL(Words.CANCEL):
    cancel_exch[op_cancel] = ROUTE_EXCHANGE_ADD
    cancel_port[op_cancel] = ROUTE_PORTFOLIO_ADD

for word in _T_ALL(Words.EXCHANGES):
    ROUTES[word] = {}
    ROUTES[word].update(add_exch)
    ROUTES[word].update(mod_exch)
    ROUTES[word].update(del_exch)
    ROUTES[word].update(cancel_exch)

for word in _T_ALL(Words.PORTFOLIOS):
    ROUTES[word] = {}
    ROUTES[word].update(add_port)
    ROUTES[word].update(mod_port)
    ROUTES[word].update(del_port)
    ROUTES[word].update(cancel_port)

for word in _T_ALL(Words.LOAD_TRADES):
    ROUTES[word] = ROUTE_LOAD_TRADES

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
# for word in _T_ALL(Words.PORTFOLIOS):
#     for operation in _T_ALL(Words.ADD):
#         ROUTES[word] = {}
#         ROUTES[word][operation] = ROUTE_PORTFOLIO_ADD
#     for operation in _T_ALL(Words.MOD):
#         ROUTES[word] = {}
#         ROUTES[word][operation] = ROUTE_PORTFOLIO_MOD
#     for operation in _T_ALL(Words.DEL):
#         ROUTES[word] = {}
#         ROUTES[word][operation] = ROUTE_PORTFOLIO_DEL
#

# ROUTES = {
#     constants.EXCHANGES: {
#         constants.ADD: ROUTE_EXCHANGE_ADD,
#         constants.MOD: ROUTE_EXCHANGE_MOD,
#         constants.DEL: ROUTE_EXCHANGE_DEL
#     },
#     constants.PORTFOLIOS: {
#         constants.ADD: ROUTE_PORTFOLIO_ADD,
#         constants.MOD: ROUTE_PORTFOLIO_MOD,
#         constants.DEL: ROUTE_PORTFOLIO_DEL
#     },
#     constants.LOAD_TRADES: ROUTE_LOAD_TRADES
# }
