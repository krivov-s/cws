from datetime import datetime
from telegram.ext import ConversationHandler
from django.conf import settings
import core.common.constants as constants
import tgbot.bot_keyboards as keyboards
import tgbot.handlers.reg_man_deposit_workers as workers
# from telegram import Update
# from telegram.ext import CallbackContext
# from tgbot import bot_helpers

ROUTE_DO_DEPOSIT = {
    "start": {
        "next_state": {
            "handler_name": "enter_wallet",
            "send_message": "Введите кошелек (тикет монеты), который необходимо пополнить. "
                            "При вводе тикета монеты, которая в системе не существует - будет создана "
                            "и сама монета, и кошелек для нее. ВНИМАНИЕ! ЕСЛИ БУДЕТ ВВЕДЕНА МОНЕТА, КОТОРАЯ НЕ  "
                            "ТОРГУЕТСЯ НА ПОДДЕРЖИВАЕМЫХ БИРЖАХ, ОБНОВЛЕНИЕ КОТИРОВОК ПРОИСХОДИТЬ НЕ БУДЕТ!",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    "enter_wallet": {
        "next_state": {
            "handler_name": "enter_volume",
            "send_message": "Введите объем пополнения",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    "enter_volume": {
        "next_state": {
            "handler_name": workers.do_deposit,
            "send_message": "Выполняетс регистрация в системе суммы внесенного депозита",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    }

ROUTE_DO_WITHDRAWAL = {
    "start": {
        "next_state": {
            "handler_name": "enter_wallet",
            "send_message": "Введите кошелек (тикет монеты), c которого необходимо вывести средства",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    "enter_wallet": {
        "next_state": {
            "handler_name": "enter_volume",
            "send_message": "Введите объем вывода",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    "enter_volume": {
        "next_state": {
            "handler_name": workers.check_open_positions,
            "send_message": "",
            "reply_markup_type": "",
            "reply_markup_val": None},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_deposit}},
    "choose_deal": {
        "next_state": {
            "handler_name": workers.do_withdrawal,
            "send_message": "Есть несколько портфелей, в котором присутствует открытые позиции по монете этого кошелька. "
                            "При выводе средств сумма вывода должна быть убрана из активной позиции. Выберите из какой.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_deal_portfolios_for_wallet(context.user_data['wallet'])).inline(update)"},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions}},
    }

ROUTES = {
    constants.DO_DEPOSIT: ROUTE_DO_DEPOSIT,
    constants.DO_WITHDRAWAL: ROUTE_DO_WITHDRAWAL,
}
