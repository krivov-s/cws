from datetime import datetime
from telegram.ext import ConversationHandler
from django.conf import settings
import core.common.constants as constants
import tgbot.bot_keyboards as keyboards
import tgbot.handlers.reg_queries_workers as workers
from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL

# from telegram import Update
# from telegram.ext import CallbackContext
# from tgbot import bot_helpers

ROUTE_PNL = {
    "name": "Get PNL",
    "start": {
        "next_state": {
            "handler_name": "choose_interval",
            "send_message": "Выберите интервал дат",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.intervals.inline(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "choose_interval": {
        "check_datatype": "",
        "data_name": "interval",
        "choose_portfolio_coin": {
            "handler_name": "choose_portfolio_coin",        # workers.do_request_pnl
            "send_message": "PNL по портфелю или по монете?",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.pnl_step1.inline(update)"},
        "enter_date_1": {
            "handler_name": "enter_date_1",
            "send_message": "Введите дату начала периода",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "enter_date_1": {
        "data_name": "date_1",
        "check_datatype": "datetime",
        "next_state": {
            "handler_name": "enter_date_2",
            "send_message": "Введите дату окончания периода",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.cancel.buttons(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "enter_date_2": {
        "data_name": "date_2",
        "check_datatype": "datetime",
        "next_state": {
            "handler_name": "choose_portfolio_coin",        # workers.do_request_pnl
            "send_message": "PNL по портфелю или по монете?",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.pnl_step1.inline(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "choose_portfolio_coin": {
        "check_datatype": "",
        "data_name": "subject_type",
        "choose_portfolio": {
            "handler_name": "choose_portfolio",
            "send_message": "Выберите портфель",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
        "choose_coin": {
            "handler_name": "choose_coin",
            "send_message": "Выберите монету",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_coins(update, context)).inline(update)"},
        "do_pnl": {
            "handler_name": workers.do_request_pnl,
            "send_message": "...",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "choose_portfolio": {
        "check_datatype": "",
        "data_name": "portfolio_id",
        "next_state": {
            "handler_name": workers.do_request_pnl,
            "send_message": "...",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    "choose_coin": {
        "check_datatype": "",
        "data_name": "coin_id",
        "next_state": {
            "handler_name": workers.do_request_pnl,
            "send_message": "...",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "exec",
            "reply_markup_val": "return keyboards.root.buttons(update)"}},
    }


ROUTES = {}
for word in _T_ALL(Words.PNL):
    ROUTES[word] = ROUTE_PNL

    # "next_state": {
    #     "handler_name": "choose_portfolio_coin",
    #     "send_message": "PNL по портфелю или по монете?",
    #     "reply_markup_type": "exec",
    #     "reply_markup_val": "return keyboards.pnl_step1.inline(update)"},
    # #            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
