import json
from asgiref.sync import sync_to_async
from datetime import datetime, timezone
from dateutil import parser
from telegram.ext import Application
from telegram.constants import ParseMode
from telegram import Update, ReplyKeyboardRemove, Message  # , InlineKeyboardButton, InlineKeyboardMarkup     # ReplyKeyboardMarkup,
from telegram.error import TimedOut
from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext, CallbackQueryHandler  # Updater, CommandHandler,
from django.conf import settings
from common_lib import security
import core.common.constants as constants
from core.redis.redis_global import server as redis_server
from core.redis.redis_helpers import RMessageQueryReport
from core.reports import simple as reports_simple
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
from tgbot.bot_helpers import translate as _T
from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL
import tgbot.handlers.reg_queries_workers as workers
import tgbot.handlers.reg_queries_routes as routes
# from common_lib import errors
# from requests.exceptions import ConnectionError, ReadTimeout
# from telegram import InlineKeyboardButton, InlineKeyboardMarkup
# from common_lib import errors
# from django.conf import settings
# from django.db import transaction
# from tgbot.models import TelegramUser
# from django.contrib.auth.models import User
# from core.redis.redis_helpers import RMessageQueryPosition
# from core.redis.redis_helpers import RMessageQueryPNL
# from tgbot.models import TelegramUser
# from tgbot.bot_keyboards import BotKeyboard, BotKeyboardDynamic

import logging
logger = logging.getLogger(__name__)

# Сведения о состояниях диалога для конкретного пользователя
pnl_dialog_info = []
bot_app: Application


def setup_handlers(application):
    global bot_app
    bot_app = application
    application.add_handler(
        # Диалог обработки запросов по текущим открытым позициям
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.POSITIONS)), positions_start_enter_coin)],
                            states={
                                "enter_coin": [
                                    # MessageHandler(filters.Regex(keyboards.msg_cancel), cancel_positions),
                                    # Этот обработчик нужен чтобы при вводе мусора ничего не происходило
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(positions_callback)],
                                # "process_coin": [
                                #     MessageHandler(filters.Regex(keyboards.msg_cancel), cancel_positions),
                                #     MessageHandler(filters.TEXT, enter_coin)],
                            },
                            fallbacks=[MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog)]
                            )
    )
    # Диалог обработки запросов по прибылям и убыткам (отдельно по монете/по всем монетам/за день/месяц/год/запросить даты)
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.PNL)), pnl_start_enter_params)],
                            states={
                                # "choose_portfolio_coin": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_portfolio_coin": [
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(choose_portfolio_coin_callback)],
                                "choose_portfolio": [
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_coin": [
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_interval": [
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(choose_interval_callback)],
                                "enter_date_1": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "enter_date_2": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                # "pnl_confirmation": [
                                #     CallbackQueryHandler(pnl_confirmation_callback)],
                                # "process_coin": [
                                #     MessageHandler(filters.Regex(keyboards.msg_cancel), cancel_positions),
                                #     MessageHandler(filters.TEXT, enter_coin)],
                            },
                            fallbacks=[MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog)]
                            )
    )
    # Диалог обработки запросов по отчетам (отдельно по монете/по всем монетам/за день/месяц/год/запросить даты)
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.REPORTS)), rep_start_enter_params)],
                            states={
                                "rep_enter_params": [
                                    # MessageHandler(filters.Regex(keyboards.msg_cancel), cancel_positions),
                                    # MessageHandler(filters.TEXT, enter_coin),
                                    MessageHandler(filters.TEXT, stay_here),
                                    CallbackQueryHandler(rep_callback)],
                                "rep_enter_date_1": [
                                    MessageHandler(filters.TEXT, rep_enter_date_1)],
                                "rep_enter_date_2": [
                                    MessageHandler(filters.TEXT, rep_enter_date_2)],
                                "rep_enter_coin": [
                                    MessageHandler(filters.TEXT, rep_enter_coin)],
                                # "rep_confirmation": [
                                #     CallbackQueryHandler(rep_confirmation_callback)],
                                # "process_coin": [
                                #     MessageHandler(filters.Regex(keyboards.msg_cancel), cancel_positions),
                                #     MessageHandler(filters.TEXT, enter_coin)],
                            },
                            fallbacks=[MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog)]
                            )
    )


# region =================================== Выбор монет и получение позиций ==================================
async def positions_start_enter_coin(update: Update, context: CallbackContext):
    tg_user_id = str(update.message.from_user.id)
    try:
        coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
        if len(coins) <= 0:
            await update.message.reply_text("Открытые позиции отсутствуют.",
                                            parse_mode=ParseMode.HTML,
                                            reply_markup=keyboards.kb_root)
            return ConversationHandler.END
        else:
            kb = keyboards.BotKeyboard(coins, footer=[Words.CANCEL])
            await update.message.reply_text("Выберите позицию",
                                            parse_mode=ParseMode.HTML,
                                            reply_markup=kb.inline(update))
            # message: Message = await update.get_bot().sendMessage(update.effective_chat.id,
            #                                    "Выберите позицию",
            #                                    reply_markup=ReplyKeyboardRemove())
            # await message.edit_reply_markup(reply_markup=kb.inline(update))
            # .sendMessage(reply_markup(reply_markup=ReplyKeyboardRemove)
            # reply_inline = keyboards.get_coins_inline_kb(coins, 3)
            # await update.message.reply_text("Выберите позицию",
            #                                 parse_mode=ParseMode.HTML,
            #                                 reply_markup=reply_inline)
            context.user_data['current_state'] = "enter_coin"
            return "enter_coin"
    except TimedOut:
        await update.message.reply_text("Ошибка при обработке запроса: TimedOut", reply_markup=keyboards.kb_root)
        return ConversationHandler.END
    except Exception as ex:
        logger.error(ex)
        await update.message.reply_text("Ошибка при обработке запроса", reply_markup=keyboards.kb_root)
        return ConversationHandler.END


async def positions_callback(update: Update, _):
    query = update.callback_query
    symbol = query.data
    # user_name = update.effective_user.name

    if symbol == Words.CANCEL.name:
        # await query.answer(text="Возврат в основное меню")
        await query.answer()
        await query.edit_message_text(text=f"Возврат в основное меню")
        return ConversationHandler.END
    else:
        if symbol == Words.ALL_POSITIONS:
            await query.edit_message_text(text=f"Отчет по всем позициям")
        else:
            await query.edit_message_text(text=f"Отчет по позиции {symbol}")

        return await workers.do_query_position(update)
# endregion


# region =================================== Выбор монет и получение pnl ==================================
async def pnl_start_enter_params(update: Update, context: CallbackContext):
    try:
        tguser = await bot_helpers.check_user(update)
        tg_user_id = str(update.effective_user.id)
        # coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
        # reply_inline = keyboards.get_coins_inline_kb(coins, 3)
        context.user_data['user'] = tguser.user
        context.user_data['operation'] = update.message.text
        context.user_data['route'] = routes.ROUTES[update.message.text]
        context.user_data['current_state'] = "start"
        context.user_data['interval'] = ""
        context.user_data['date_1'] = ""
        context.user_data['date_2'] = ""
        context.user_data['coin_id'] = ""
        context.user_data['portfolio_id'] = ""

        return await bot_helpers.process_route(update, context)
    except (security.NotAuthorized, security.PaymentRequired) as e:
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END

    # try:
    #     # coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
    #     coins = await bot_helpers.get_open_positions_coin_for_tg_user(tg_user_id)
    #     if len(coins) <= 0:
    #         await update.message.reply_text("Открытые позиции отсутствуют.",
    #                                         parse_mode=ParseMode.HTML,
    #                                         reply_markup=keyboards.kb_root)
    #         return ConversationHandler.END
    #     else:
    #         kb = BotKeyboardDynamic.get_intervals_coins(intervals=True, coins=True)
    #         await update.message.reply_text("Выберите интервал и монету",
    #                                         parse_mode=ParseMode.HTML,
    #                                         reply_markup=kb.inline(update))
    #         # await update.message.reply_text("Выберите интервал и монету",
    #         #                                 parse_mode=ParseMode.HTML,
    #         #                                 reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=True, coins=True))
    #         return "pnl_enter_params"
    # except TimedOut:
    #     await update.message.reply_text("Ошибка при обработке запроса: TimedOut", reply_markup=keyboards.kb_root)
    #     return ConversationHandler.END
    # except Exception as ex:
    #     logger.error(ex)
    #     await update.message.reply_text("Ошибка при обработке запроса", reply_markup=keyboards.kb_root)
    #     return ConversationHandler.END

async def choose_portfolio_coin_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    data = query.data
    await query.answer()
    # здесь в ифах используем receive_data поскольку нам важно получить и сохранить в user_data то что было выбрано
    # это будет поле 'subject_type'
    if data == Words.PORTFOLIO.name:
        return await bot_helpers.receive_data(update, context, next_step="choose_portfolio")
    elif data == Words.COIN.name:
        return await bot_helpers.receive_data(update, context, next_step="choose_coin")
    elif data == Words.ALL_COINS.name:
        return await bot_helpers.receive_data(update, context, next_step="do_pnl")
    elif data == Words.CANCEL.name:
        await query.edit_message_text(text=f"Возврат в основное меню")
        return ConversationHandler.END
    else:
        await query.edit_message_text(text=f"Не понял что было выбрано. Возврат в основное меню")
        return ConversationHandler.END

async def choose_interval_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    data = query.data
    await query.answer()
    context.user_data['interval'] = data
    if data == Words.CANCEL.name:
        return await bot_helpers.process_route(update, context, "cancel")
        # await query.edit_message_text(text=f"Возврат в основное меню")
        # return ConversationHandler.END
    elif data in [Words.DAY.name, Words.WEEK.name,
                  Words.MONTH.name, Words.YEAR.name,
                  Words.TOTAL.name]:
        # enum_object = Words.__members__[data]
        # await query.edit_message_text(_T(update, enum_object))
        return await bot_helpers.process_route(update, context, "choose_portfolio_coin")
    elif data == Words.DATES.name:
        return await bot_helpers.process_route(update, context, "enter_date_1")
    # elif data == Words.ALL_COINS.name:
    #     # устанавливаем монеты
    #     context.user_data['coin'] = constants.ALL_COINS
    #     if not __interval_set_up(context):
    #         await query.edit_message_text(text=f"Выберите интервал",
    #                                       reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=True, coins=False))
    # elif data == Words.SET_COIN.name:
    #     # await query.answer(text="Укажите монету")
    #     await query.answer()
    #     await query.edit_message_text(text=f"Введите тикет монеты")
    #     return "pnl_enter_coin"
    # else:
    #     return ConversationHandler.END
    #
    # if __interval_set_up(context) and context.user_data['coin'] != "":
    #     # ФОРМИРУЕМ ЗАПРОС В REDIS И ЗАВЕРШАЕМ ДИАЛОГ
    #     return await workers.do_request_pnl(update, context)
    #     # return await __reply_ask_confirmation(update, context,
    #     #                                       f"Подготовка отчета PnL'",
    #     #                                       "pnl_confirmation")
    # else:
    #     return "pnl_enter_params"

def __interval_set_up(context: CallbackContext) -> bool:
    if context.user_data['interval'] != "":
        if context.user_data['interval'] != constants.DATES:
            return True
        else:
            if context.user_data['date_1'] != "" and context.user_data['date_2'] != "":
                return True
            else:
                return False
    else:
        return False
# endregion


async def cancel_dialog(update: Update, _):
    await update.message.reply_text(text='Возврат в основное меню', reply_markup=keyboards.kb_root)
    return ConversationHandler.END

async def stay_here(update: Update, context: CallbackContext):
    # await update.message.reply_text(text='Нафиг...')
    current_state = context.user_data['current_state']
    return current_state


# region =================================== Выбор монет и подготовка отчетов ==================================
async def rep_start_enter_params(update: Update, context: CallbackContext):
    # tg_user_id = update.message.from_user.id
    # coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
    # reply_inline = keyboards.get_coins_inline_kb(coins, 3)
    context.user_data['rep_name'] = ""
    context.user_data['interval'] = ""
    context.user_data['date_1'] = ""
    context.user_data['date_2'] = ""
    context.user_data['coin'] = ""

    try:
        # logger.info("Выбор отчета")
        await update.message.reply_text(_T(update, Words.SELECT_REPORT),
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.reports.inline(update))
        # logger.info("Сообщение в чат отправлено")
    except TimedOut:
        err_msg = "Ошибка при обработке запроса: TimedOut"
        logger.error(err_msg)
        await update.message.reply_text(err_msg, reply_markup=keyboards.kb_root)
        return ConversationHandler.END
    except Exception as ex:
        logger.error(ex)
        await update.message.reply_text("Ошибка при обработке запроса", reply_markup=keyboards.kb_root)
        return ConversationHandler.END

    return "rep_enter_params"


async def rep_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    data = query.data
    # user_id = update.effective_user.id
    # chat_id = query.message.chat_id
    # user_name = update.effective_user.name

    # await update.message.reply_text("Выберите интервал и монету",
    #                                 parse_mode=ParseMode.HTML,
    #                                 reply_markup=keyboards.kb_intervals_coins_inline(intervals=True, coins=True))

    try:
        if data == Words.CANCEL.name:
            await query.answer()
            await query.edit_message_text(text=f"Возврат в основное меню")
            return ConversationHandler.END
        elif data == Words.REPORT_DEPO.name:
            # ----------------------------------------------------------------------------------------------------
            # Для подготовки отчета по портфелю никаких доп. данных не требуется - сразу же выдаем команду в redis
            # ----------------------------------------------------------------------------------------------------
            await query.answer()
            await query.edit_message_text(text=f"Подготовка отчета по депозиту")
            chat_id = query.message.chat_id if query.message is not None else 0
            msg = RMessageQueryReport()
            msg.tg_chat_id = chat_id
            msg.tg_user_id = query.from_user.id
            msg.report_name = data
            await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_REPORT, msg.get_json())
            return ConversationHandler.END
        elif data == Words.PORTFOLIO.name:
            # ----------------------------------------------------------------------------------------------------
            # Для подготовки отчета по портфелю никаких доп. данных не требуется - сразу же выдаем команду в redis
            # ----------------------------------------------------------------------------------------------------
            await query.answer()
            await query.edit_message_text(text=f"Подготовка отчета по портфелю")
            chat_id = query.message.chat_id if query.message is not None else 0
            msg = RMessageQueryReport()
            msg.tg_chat_id = chat_id
            msg.tg_user_id = query.from_user.id
            msg.report_name = data
            await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_REPORT, msg.get_json())
            return ConversationHandler.END
        elif data == Words.REPORT_DEALS.name:
            context.user_data['report_name'] = data
            await query.answer()
            await query.edit_message_text(text=f"Выберите интервал и монету",
                                          reply_markup=keyboards.BotKeyboardDynamic.get_intervals_coins(intervals=True, coins=True).inline(update))
            return "rep_enter_params"
        elif data in [Words.DAY.name, Words.WEEK.name,
                      Words.MONTH.name, Words.YEAR.name,
                      Words.TOTAL.name]:
            context.user_data['interval'] = data
            if data == Words.DATES.name:
                if context.user_data['date_1'] == "":
                    # await query.answer(text="Ввод диапазона дат")
                    await query.answer()
                    await query.edit_message_text(text=_T(update, Words.ENTER_DATE_BEGIN))
                    return "rep_enter_date_1"
                else:
                    # await query.answer(text="Ввод диапазона дат")
                    await query.answer()
                    await query.edit_message_text(text=_T(update, Words.ENTER_DATE_END))
                    return "rep_enter_date_2"
            else:
                if __interval_set_up(context):
                    await query.edit_message_text(text=_T(update, Words.CHOOSE_COIN),
                                                  reply_markup=keyboards.BotKeyboardDynamic.get_intervals_coins(intervals=False, coins=True).inline(update))
                else:
                    await query.edit_message_text(text=f"...")

        elif data == Words.ALL_COINS.name:
            # устанавливаем монеты
            context.user_data['coin'] = Words.ALL_COINS.name
            await query.answer()
            if not __interval_set_up(context):
                await query.edit_message_text(text=_T(update, Words.CHOOSE_INTERVAL),
                                              reply_markup=keyboards.BotKeyboardDynamic.get_intervals_coins(intervals=True, coins=False).inline(update))
            else:
                await query.edit_message_text(text=_T(update, Words.ALL_COINS))

        elif data == Words.SET_COIN.name:
            await query.answer()
            await query.edit_message_text(text=_T(update, Words.SET_COIN))
            return "rep_enter_coin"
        else:
            return ConversationHandler.END

        if __interval_set_up(context) and context.user_data['coin'] != "":
            return await workers.do_request_report(update, context)
            # return await __reply_ask_confirmation(update, context,
            #                                       f"Подготовка отчета '{context.user_data['report_name']}'",
            #                                       "rep_confirmation")
        else:
            return "rep_enter_params"
    except TimedOut:
        err_msg = "Ошибка при обработке запроса: TimedOut"
        logger.error(err_msg)
        await update.message.reply_text(err_msg, reply_markup=keyboards.root.buttons(update))
        return ConversationHandler.END
    except Exception as ex:
        logger.error(ex)
        await update.message.reply_text("Ошибка при обработке запроса", reply_markup=keyboards.root.buttons(update))
        return ConversationHandler.END


async def rep_enter_date_1(update: Update, context: CallbackContext):
    try:
        # Учитывая что вводится только дата, принудительно ставим timezone=utc
        dt = parser.parse(update.message.text).replace(tzinfo=timezone.utc)
        context.user_data['date_1'] = dt.strftime(settings.DATETIME_FORMAT_FULL)
    except ValueError:
        await update.message.reply_text(f"Некорректное значение даты. Введите еще раз.")
        return "rep_enter_date_1"

    if context.user_data['date_2'] == "":
        await update.message.reply_text(f"Введите дату окончания интервала.")
        return "rep_enter_date_2"
    else:
        # Дата окончания интервала уже введена
        return await workers.do_request_report(update, context)
        # return await __reply_ask_confirmation(update, context,
        #                                       f"Подготовка отчета '{context.user_data['report_name']}'",
        #                                       "rep_confirmation")


async def rep_enter_date_2(update: Update, context: CallbackContext):
    try:
        # Учитывая что вводится только дата, принудительно ставим timezone=utc
        dt = parser.parse(update.message.text).replace(tzinfo=timezone.utc)
        context.user_data['date_2'] = dt.strftime(settings.DATETIME_FORMAT_FULL)
    except ValueError:
        await update.message.reply_text(f"Некорректное значение даты. Введите еще раз.")
        return "rep_enter_date_2"

    if context.user_data['date_1'] == datetime.min:
        await update.message.reply_text(f"Введите дату начала интервала.")
        return "rep_enter_date_1"
    else:
        # Дата начала интервала уже введена
        # Проверяем, введена ли уже монета.
        if context.user_data['coin'] != "":
            # Если да - уходим на подтверждение
            return await workers.do_request_report(update, context)
            # return await __reply_ask_confirmation(update, context,
            #                                       f"Подготовка отчета '{context.user_data['report_name']}'",
            #                                       "rep_confirmation")
        else:
            # Если нет - возвращаемся в inline-меню для выбора параметров
            await update.message.reply_text("Выберите монету",
                                            reply_markup=keyboards.BotKeyboardDynamic.get_intervals_coins(
                                                intervals=False, coins=True).inline(update))
                                            # reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=False, coins=True))

            return "rep_enter_params"


async def rep_enter_coin(update: Update, context: CallbackContext):
    context.user_data['coin'] = update.message.text
    if __interval_set_up(context):
        # Если интервал уже устеновлен - уходим на подтверждение
        return await workers.do_request_report(update, context)
        # return await __reply_ask_confirmation(update, context,
        #                                       f"Подготовка отчета '{context.user_data['report_name']}'",
        #                                       "rep_confirmation")
    else:
        # Если интервал не устеновлен - возвращаемся к выбору интервала
        await update.message.reply_text("Выберите интервал",
                                        reply_markup=keyboards.BotKeyboardDynamic.get_intervals_coins(
                                            intervals=True, coins=False).inline(update))
        # reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=True, coins=False))
        return "rep_enter_params"


# async def rep_confirmation_callback(update: Update, context: CallbackContext):
#     global bot_app
#     query = update.callback_query
#     data = query.data
#     chat_id = query.message.chat_id if query.message is not None else 0
#     if data != constants.YES:
#         # await query.answer(text="Подтверждение не получено. Процесс отменен.")
#         await query.answer()
#         await query.edit_message_text(text=f"Подтверждение не получено.")
#         if chat_id != 0:
#             await bot_app.bot.send_message(chat_id=chat_id, text="Процесс отменен.", reply_markup=keyboards.kb_root)
#         return ConversationHandler.END
#     else:
#         # result, exch_or_error = await sync_to_async(UserExchange.delete_exchange_by_tguser)(
#         #                                 telegram_user_id=update.effective_user.id,
#         #                                 name=context.user_data['exchange'],
#         msg = RMessageQueryReport()
#         msg.tg_chat_id = chat_id
#         msg.tg_user_id = query.from_user.id
#         msg.report_name = context.user_data['report_name']
#         msg.coin = context.user_data['coin']
#         msg.interval = context.user_data['interval']
#         msg.date_1 = context.user_data['date_1']
#         msg.date_2 = context.user_data['date_2']
#         await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_REPORT, msg.get_json())
#         await query.answer()
#         await query.edit_message_text(text=query.message.text + " => ДА")
#         # if chat_id != 0:
#         #     await bot_app.bot.send_message(chat_id=chat_id, text="Запрос на подготовку отправлен.", reply_markup=keyboards.kb_root)
#         return ConversationHandler.END
#

# async def __reply_ask_confirmation(update: Update, context: CallbackContext, msg_prefix: str, return_state: str):
#     msg = __prepare_confirmation_str(context, msg_prefix)
#     query = update.callback_query
#     if query is not None:
#         # Сюда попали из Callback-функции
#         # await query.answer(text="Запрос подтверждения")
#         await query.answer()
#         await query.edit_message_text(text=f"{msg}", reply_markup=keyboards.kb_yes_no_inline)
#     else:
#         # Сюда попали из прямого ввода информации в чат
#         await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_yes_no_inline)
#
#     return return_state
#
#
# def __prepare_confirmation_str(context: CallbackContext, msg_prefix: str) -> str:
#     interval = context.user_data['interval']
#     date_1 = context.user_data['date_1']
#     date_2 = context.user_data['date_2']
#     coin = context.user_data['coin']
#     if interval == constants.DATES:
#         dt1 = parser.parse(date_1)
#         dt2 = parser.parse(date_2)
#         msg_dates = f"за период с {dt1.strftime('%d.%m.%Y')} по {dt2.strftime('%d.%m.%Y')}"
#     else:
#         msg_dates = f"за интервал: {interval}"
#     if coin == constants.ALL_COINS:
#         msg_coin = f"по всем отторгованным монетам"
#     else:
#         msg_coin = f"по монете {coin}"
#     return f"{msg_prefix} {msg_dates} {msg_coin}. Все правильно?"
# endregion


# async def pnl_confirmation_callback(update: Update, context: CallbackContext):
#     global bot_app
#     query = update.callback_query
#     data = query.data
#     chat_id = query.message.chat_id if query.message is not None else 0
#     if data != constants.YES:
#         # await query.answer(text="Подтверждение не получено. Процесс отменен.")
#         await query.answer()
#         await query.edit_message_text(text=f"Подтверждение не получено.")
#         if chat_id != 0:
#             await bot_app.bot.send_message(chat_id=chat_id, text="Процесс отменен.", reply_markup=keyboards.kb_root)
#         return ConversationHandler.END
#     else:
#         # result, exch_or_error = await sync_to_async(UserExchange.delete_exchange_by_tguser)(
#         #                                 telegram_user_id=update.effective_user.id,
#         #                                 name=context.user_data['exchange'],
#         msg = RMessageQueryPNL()
#         msg.tg_chat_id = chat_id
#         msg.tg_user_id = query.from_user.id
#         msg.coin = context.user_data['coin']
#         msg.interval = context.user_data['interval']
#         msg.date_1 = context.user_data['date_1']
#         msg.date_2 = context.user_data['date_2']
#         await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_PNL, msg.get_json())
#         await query.answer()
#         await query.edit_message_text(text=query.message.text + " => ДА")
#         # if chat_id != 0:
#         #     await bot_app.bot.send_message(chat_id=chat_id, text="Запрос на подготовку отправлен.", reply_markup=keyboards.kb_root)
#         return ConversationHandler.END
#
#
# async def __pnl_reply_ask_confirmation(update: Update, context: CallbackContext):
#     msg = __pnl_prepare_confirmation_str(context)
#     query = update.callback_query
#     if query is not None:
#         # Сюда попали из Callback-функции
#         # await query.answer(text="Запрос подтверждения")
#         await query.answer()
#         await query.edit_message_text(text=f"{msg}", reply_markup=keyboards.kb_yes_no_inline)
#     else:
#         # Сюда попали из прямого ввода информации в чат
#         await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_yes_no_inline)
#
#     return "pnl_confirmation"


# def __pnl_prepare_confirmation_str(context: CallbackContext) -> str:
#     interval = context.user_data['interval']
#     date_1 = context.user_data['date_1']
#     date_2 = context.user_data['date_2']
#     coin = context.user_data['coin']
#     if interval == constants.DATES:
#         msg_dates = f"за период с {date_1} по {date_2}"
#     else:
#         msg_dates = f"за интервал: {interval}"
#     if coin == constants.ALL_COINS:
#         msg_coin = f"по всем отторгованным монетам"
#     else:
#         msg_coin = f"по монете {coin}"
#     return f"Подготовка данных по PnL {msg_dates} {msg_coin}. Все правильно?"

# async def enter_coin(update: Update, context: CallbackContext):
#     coin = update.message.text
#     user_id = update.message.from_user.id
#     user_name = update.message.from_user.name
#     chat_id = update.message.chat_id
#     request = {'coin': coin, 'tg_user_id': user_id, 'tg_chat_id': chat_id}
#     await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_TG_POSITIONS, json.dumps(request, ensure_ascii=False))
#     # await update.message.reply_text(f"Запрос на позицию по монете {coin} для пользователя {user_name} отправлен в очередь.",
#     #                                 parse_mode=ParseMode.HTML,
#     #                                 reply_markup=keyboards.kb_cancel)
#     return "enter_coin"

    # coin = update.message.text
    # user_id = update.message.from_user.id
    # user_name = update.message.from_user.name
    # chat_id = update.message.chat_id
    # request = {'coin': coin, 'tg_user_id': user_id, 'tg_chat_id': chat_id}
    # await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_TG_POSITIONS, json.dumps(request, ensure_ascii=False))
    # await update.message.reply_text(f"Запрос на позицию по монете {coin} для пользователя {user_name} отправлен в очередь.",
    #                                 parse_mode=ParseMode.HTML,
    #                                 reply_markup=keyboards.kb_cancel)
    # return "enter_coin"


# async def pnl_enter_date_1(update: Update, context: CallbackContext):
#     try:
#         dt = parser.parse(update.message.text).replace(tzinfo=timezone.utc)
#         context.user_data['date_1'] = dt.strftime(settings.DATETIME_FORMAT_FULL)
#     except ValueError:
#         await update.message.reply_text(f"Некорректное значение даты. Введите еще раз.")
#         return "pnl_enter_date_1"
#
#     if context.user_data['date_2'] == "":
#         await update.message.reply_text(f"Введите дату окончания интервала.")
#         return "pnl_enter_date_2"
#     else:
#         # Дата окончания интервала уже введена
#         if context.user_data['coin'] != "":
#             return await workers.do_request_pnl(update, context)
#             # return await __reply_ask_confirmation(update, context,
#             #                                       f"Подготовка отчета PnL'",
#             #                                       "pnl_confirmation")
#         else:
#             return "pnl_enter_coin"
#
#
# async def pnl_enter_date_2(update: Update, context: CallbackContext):
#     try:
#         dt = parser.parse(update.message.text).replace(tzinfo=timezone.utc)
#         context.user_data['date_2'] = dt.strftime(settings.DATETIME_FORMAT_FULL)
#     except ValueError:
#         await update.message.reply_text(f"Некорректное значение даты. Введите еще раз.")
#         return "pnl_enter_date_2"
#
#     if context.user_data['date_1'] == "":
#         await update.message.reply_text(f"Введите дату начала интервала.")
#         return "pnl_enter_date_1"
#     else:
#         # Дата начала интервала уже введена
#         # Проверяем, введена ли уже монета.
#         if context.user_data['coin'] != "":
#             if __interval_set_up(context):
#                 # Если да - уходим на подтверждение
#                 return await workers.do_request_pnl(update, context)
#                 # return await __reply_ask_confirmation(update, context,
#                 #                                       f"Подготовка отчета PnL'",
#                 #                                       "pnl_confirmation")
#             else:
#                 return "pnl_start_enter_params"
#         else:
#             # Если нет - возвращаемся в inline-меню для выбора параметров
#             await update.message.reply_text("Выберите монету",
#                                             reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=False, coins=True))
#             return "pnl_enter_params"
#
#
# async def pnl_enter_coin(update: Update, context: CallbackContext):
#     context.user_data['coin'] = update.message.text
#     if __interval_set_up(context):
#         # Если интервал уже устеновлен - уходим на подтверждение
#         return await workers.do_request_pnl(update, context)
#         # return await __reply_ask_confirmation(update, context,
#         #                                       f"Подготовка отчета PnL'",
#         #                                       "pnl_confirmation")
#     else:
#         # Если интервал не устеновлен - возвращаемся к выбору интервала
#         await update.message.reply_text("Выберите интервал",
#                                         reply_markup=keyboards.get_intervals_coins_inline_kb(intervals=True, coins=False))
#         return "pnl_enter_params"
#
