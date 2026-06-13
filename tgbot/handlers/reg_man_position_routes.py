from datetime import datetime
from telegram.ext import ConversationHandler
from django.conf import settings
import core.common.constants as constants
import tgbot.bot_keyboards as keyboards
import tgbot.handlers.reg_man_position_workers as workers

# from telegram import Update
# from telegram.ext import CallbackContext
# from tgbot import bot_helpers

ROUTE_ADD_POSITION = {
    "name": "Добавление позиции",
    "start": {
        "next_state": {
            "handler_name": "choose_portfolio",
            "send_message": "Выберите портфель, в который будет добавлена позиция",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio": {
        "data_name": "portfolio_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_exchange",
            "send_message": "Выберите биржу, на которой была открыта позиция.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_exchanges(update)).inline(update)"},
    #        "reply_markup_val": "return await sync_to_async(keyboards.get_exchanges_inline_kb)(update.effective_user.id)"},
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
    "choose_exchange": {
        "data_name": "exchange_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "enter_coin_pair",
            "send_message": "Введите торговую пару. Если позиция по этой паре уже существует - в нее будут внесены "
                            "изменения, новая запись создана не будет.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_coin_pair": {
        "data_name": "coin_pair",
        "check_datatype": "",
        "next_state": {
            "handler_name": "enter_volume",
            "send_message": "Введите объем.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_volume": {
        "data_name": "volume",
        "check_datatype": "float",
        "next_state": {
            "handler_name": "enter_rate",
            "send_message": "Введите ставку.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_rate": {
        "data_name": "rate",
        "check_datatype": "float",
        "next_state": {
            "handler_name": "enter_date",
            "send_message": f"Введите дату и время регистрации сделки (пример ввода: {datetime.now():{settings.DATETIME_FORMAT_TRADE}})",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_date": {
        "data_name": "date",
        "check_datatype": "datetime",
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Подтверждаете создание создание новой позиции с заданными параметрами?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.add_position,
            "send_message": "Выполняется создание новой позиции.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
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
ROUTE_MOD_POSITION_START = {
    "name": "Изменение позиции",
    "start": {
        "next_state": {
            "handler_name": "choose_portfolio",
            "send_message": "Выберите портфель, в котором будет изменена позиция.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio": {
        "data_name": "portfolio_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_position",
            "send_message": "Выберите позицию из выбранного портфеля, в которую нужно внести изменения.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_deals(context.user_data['portfolio_id'])).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_deals_inline_kb)(context.user_data['portfolio_id'])"},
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
    "choose_position": {
        "data_name": "deal_id",
        "check_datatype": "int",
        "next_state": {
            "handler_name": "mod_position_choose_what_to_do",
            "send_message": "Что делаем?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_actions_with_position_inline},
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
    "mod_position_choose_what_to_do": {
        "next_state": {
            "handler_name": ConversationHandler.END,
            "send_message": "ЭТОГО СООБЩЕНИЯ НЕ ДОЛЖНО БЫТЬ! ЗДЕСЬ УЖЕ ДОЛЖЕН РАБОТАТЬ ДРУГОЙ МАРШРУТ",
            "reply_markup_type": "",
            "reply_markup_val": keyboards.kb_man_positions},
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
ROUTE_MOD_POSITION_ADD_TRADE = {
    "name": "Изменить позицию - добавить трейд",
    "start": {
        "next_state": {
            "handler_name": "choose_exchange",
            "send_message": "Выберите биржу, на которой был совершен трейд.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_exchanges(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_exchanges_inline_kb)(update.effective_user.id)"},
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
    "choose_exchange": {
        "data_name": "exchange_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_trade_dir",
            "send_message": "Выберите направление трейда",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_buy_sell_inline},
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
    "choose_trade_dir": {
        "data_name": "trade_dir",
        "check_datatype": "",
        "next_state": {
            "handler_name": "enter_volume",
            "send_message": "Введите объем трейда",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_volume": {
        "data_name": "volume",
        "check_datatype": "float",
        "next_state": {
            "handler_name": "enter_rate",
            "send_message": "Введите ставку",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_rate": {
        "data_name": "rate",
        "check_datatype": "float",
        "next_state": {
            "handler_name": "enter_date",
            "send_message": f"Введите дату и время регистрации трейда (пример ввода: {datetime.now():{settings.DATETIME_FORMAT_TRADE}})",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_date": {
        "data_name": "date",
        "check_datatype": "datetime",
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Подтверждаете создание регистрацию нового трейда с заданными параметрами?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.mod_position_add_trade,
            "send_message": "Выполняется добавление нового трейда.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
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
ROUTE_MOD_POSITION_DEL_TRADE = {
    "name": "Изменение позиции - удаление трейда",
    "start": {
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Удаление трейдов из выбранной позиции. <b>Удаляются только трейды, введенные вручную.</b> "
                            "Если последний трейд в сделке введен вручную, он будет удален. Вы уверены?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.mod_position_del_trade,
            "send_message": "Удаление трейда...",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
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
ROUTE_MOD_POSITION_SET_COMMENT = {
    "name": "Комментарий позиции",
    "start": {
        "next_state": {
            "handler_name": "enter_comment",
            "send_message": "Введите новый комментарий к позиции",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions}
        },
    "enter_comment": {
        "data_name": "comment",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.mod_position_comment,
            "send_message": "",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
        "cancel": {
            "handler_name": ConversationHandler.END,
            "send_message": "Отмена",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
        "error": {
            "handler_name": ConversationHandler.END,
            "send_message": "Ошибка при обработке запроса",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions}
        },
    }
ROUTE_DEL_POSITION = {
    "name": "Удаление позиции",
    "start": {
        "next_state": {
            "handler_name": "choose_portfolio",
            "send_message": "Выберите портфель",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio": {
        "data_name": "portfolio_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_position",
            "send_message": "Выберите позицию из выбранного портфеля, которую собираетесь удалить полностью.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_deals(context.user_data['portfolio_id'])).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_deals_inline_kb)(context.user_data['portfolio_id'])"},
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
    "choose_position": {
        "data_name": "deal_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Будут удалена и сделка и все трейды. Если был сделан вывод средств из кошелька "
                            "базовой монеты сделки - сумма в кошельке будет восстановлена, вывод отменен. "
                            "Подтверждаете полное удаление выбранной сделки?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.del_position,
            "send_message": "",
            "reply_markup_type": "",
            "reply_markup_val": None},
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

ROUTE_MOVE_WHOLE_POSITION = {
    "name": "Перенос позиции",
    "start": {
        "next_state": {
            "handler_name": "choose_portfolio_1",
            "send_message": "Перенос позиции между портфелями. Выберите портфель - источник, где сейчас находится позиция.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio_1": {
        "data_name": "portfolio_id_1",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_position",
            "send_message": "Выберите позицию, которую нужно перенести в другой портфель.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_deals(context.user_data['portfolio_id_1'])).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_deals_inline_kb)(context.user_data['portfolio_id_1'])"},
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
    "choose_position": {
        "data_name": "deal_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_portfolio_2",
            "send_message": "Выберите портфель, в который нужно перенести позицию.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio_2": {
        "data_name": "portfolio_id_2",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Выбранная позиция (и все трейды) будут перенесены между портфелями. Продолжаем?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.move_whole_position,
            "send_message": "",
            "reply_markup_type": "",
            "reply_markup_val": None},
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
ROUTE_MOVE_PART_POSITION = {
    "name": "Перенос части позиции",
    "start": {
        "next_state": {
            "handler_name": "choose_portfolio_1",
            "send_message": "Перенос части позиции между портфелями. Переносятся отдельные трейды, поштучно, "
                            "начиная с наиболее позднего. Если в портфеле, куда переносятся трейды такой позиции нет - "
                            "она будет создана, если есть - то перенос произойдет только, если даты совершения трейдов "
                            "позже даты наиболее позднего существуюещго трейда.\n"
                            "Выберите портфель - источник, где находится позиция.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio_1": {
        "data_name": "portfolio_id_1",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_position",
            "send_message": "Выберите позицию, наиболее поздний трейд из которой будет перенесен в другой портфель.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await keyboards.BotKeyboardDynamic.get_deals(context.user_data['portfolio_id_1'])).inline(update)"},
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
    "choose_position": {
        "data_name": "deal_id",
        "check_datatype": "",
        "next_state": {
            "handler_name": "choose_portfolio_2",
            "send_message": "Выберите портфель, в который нужно перенести трейд.",
            "reply_markup_type": "exec",
            "reply_markup_val": "return (await BotKeyboardDynamic.get_portfolios(update)).inline(update)"},
#            "reply_markup_val": "return await sync_to_async(keyboards.get_portfolios_inline_kb)(update.effective_user.id)"},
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
    "choose_portfolio_2": {
        "data_name": "portfolio_id_2",
        "check_datatype": "",
        "next_state": {
            "handler_name": "enter_trade_count",
            "send_message": "Введите количество трейдов, которое будет перенесено.",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_cancel},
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
    "enter_trade_count": {
        "data_name": "trade_count",
        "check_datatype": "int",
        "next_state": {
            "handler_name": "choose_confirmation",
            "send_message": "Наиболее поздние трейды из выбранной позиции в заданном количестве (при их наличии) "
                            "будут перенесены. Если заданное количество трейдов больше фактического - "
                            "будут перенесены все. \nПродолжаем?",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_yes_no_inline},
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
    "choose_confirmation": {
        "data_name": "confirmation",
        "check_datatype": "",
        "next_state": {
            "handler_name": workers.move_part_position,
            "send_message": "Выпполняем проверки и делаем перенос...",
            "reply_markup_type": "const",
            "reply_markup_val": keyboards.kb_man_positions},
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
    constants.ADD_POSITION: ROUTE_ADD_POSITION,
    constants.MOD_POSITION: ROUTE_MOD_POSITION_START,
    constants.MOD_POSITION_ADD_TRADE: ROUTE_MOD_POSITION_ADD_TRADE,
    constants.MOD_POSITION_DEL_TRADE: ROUTE_MOD_POSITION_DEL_TRADE,
    constants.MOD_POSITION_SET_COMMENT: ROUTE_MOD_POSITION_SET_COMMENT,
    constants.DEL_POSITION: ROUTE_DEL_POSITION,
    constants.MOVE_WHOLE_POSITION: ROUTE_MOVE_WHOLE_POSITION,
    constants.MOVE_PART_POSITION: ROUTE_MOVE_PART_POSITION,
}

