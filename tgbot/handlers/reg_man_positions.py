from datetime import datetime  # , timezone
from asgiref.sync import sync_to_async
from telegram.constants import ParseMode
from telegram import Update  # , InlineKeyboardButton, InlineKeyboardMarkup     # , ReplyKeyboardRemove     # ReplyKeyboardMarkup,
from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext, CallbackQueryHandler  # Updater, CommandHandler,
from django.conf import settings
from core.common import constants as constants
from core.models import Trade
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
from tgbot.models import TelegramUser
import tgbot.handlers.reg_man_position_routes as reg_man_position_routes
# from telegram.ext import Application
# from telegram.error import TimedOut
# from telegram import InlineKeyboardButton, InlineKeyboardMarkup  # ReplyKeyboardMarkup
# from core.redis.redis_global import server as redis_server
# from core.redis.redis_helpers import RMessageQueryPosition
# from core.common import exch_lib
# from core.reports import simple as reports_simple
# from core.models import UserExchange
# from core.models import UserPortfolio
# import tgbot.handlers.reg_man_position_workers as reg_man_position_workers
# from common_lib import errors
# import json
# from dateutil import parser
# from core.common import trade_logic
# from core.reports import simple as reports_simple
# from core.redis.redis_helpers import RMessageQueryPNL
# from core.redis.redis_helpers import RMessageQueryReport
# from requests.exceptions import ConnectionError, ReadTimeout
# from telegram import InlineKeyboardButton, InlineKeyboardMarkup
# from common_lib import errors
# from django.conf import settings
# from django.db import transaction
# from tgbot.models import TelegramUser
# from django.contrib.auth.models import User
import logging
logger = logging.getLogger(__name__)


# region =================================== Setup handlers ==================================
def setup_handlers(application):
    application.add_handler(MessageHandler(filters.Regex(constants.MAN_POSITIONS), choose_desirable_menu))
    application.add_handler(MessageHandler(filters.Regex(constants.ROOT_MENU), return_main_menu))

    # Универсальный диалог
    application.add_handler(
        # ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.ADD_POSITION), start_add_position),
        #                                   MessageHandler(filters.Regex(constants.MOD_POSITION), start_modify_position),
        #                                   MessageHandler(filters.Regex(constants.MOD_POSITION), start_del_position)],
        ConversationHandler(entry_points=[MessageHandler(filters.Text([constants.ADD_POSITION,
                                                                       constants.MOD_POSITION,
                                                                       constants.DEL_POSITION]), start_conversation)],
                            states={
                                "choose_position": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_portfolio": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_portfolio_2": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_exchange": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "enter_coin_pair": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "enter_volume": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "enter_rate": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "enter_date": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "enter_comment": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                "choose_confirmation": [CallbackQueryHandler(bot_helpers.receive_data)],
                                "choose_trade_dir": [CallbackQueryHandler(choose_trade_dir_callback)],
                                "mod_position_choose_what_to_do": [CallbackQueryHandler(mod_position_choose_what_to_do_callback)],
                                },
                            fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position)]
                            )
       )
    application.add_handler(
            ConversationHandler(entry_points=[MessageHandler(filters.Text([constants.MOVE_WHOLE_POSITION,
                                                                           constants.MOVE_PART_POSITION]), start_conversation)],
                                states={
                                    "choose_portfolio_1": [CallbackQueryHandler(bot_helpers.receive_data)],
                                    "choose_position": [CallbackQueryHandler(bot_helpers.receive_data)],
                                    "choose_portfolio_2": [CallbackQueryHandler(bot_helpers.receive_data)],
                                    "enter_trade_count": [MessageHandler(filters.TEXT, bot_helpers.receive_data)],
                                    "choose_confirmation": [CallbackQueryHandler(bot_helpers.receive_data)],
                                },
                                fallbacks=[
                                    MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position)]
                                )
    )

# region =================================== Общие методы ==================================
async def choose_desirable_menu(update: Update, _):
    await update.message.reply_text(text="Выберите в меню нужный пункт", reply_markup=keyboards.kb_man_positions)


async def return_main_menu(update: Update, _):
    await update.message.reply_text(text="Возврат в главное меню", reply_markup=keyboards.kb_root)


async def cancel_dialog_menu_man_position(update: Update, context: CallbackContext):
    await update.message.reply_text(text="Отмена.", reply_markup=keyboards.kb_man_positions)
    return ConversationHandler.END
# endregion


async def start_conversation(update: Update, context: CallbackContext):
    try:
        tg_user_id = update.effective_user.id
        context.user_data['user'] = await sync_to_async(TelegramUser.get_django_user)(tg_user_id)
        context.user_data['operation'] = update.message.text
        context.user_data['route'] = reg_man_position_routes.ROUTES[update.message.text]
        context.user_data['current_state'] = "start"
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def mod_position_choose_what_to_do_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        trade_next_route = query.data
        context.user_data['trade_next_route'] = trade_next_route
        # Сдесь происходит переключение на другой маршрут в зависимости от выбора: добавить или удалить трейд
        context.user_data['route'] = reg_man_position_routes.ROUTES[trade_next_route]
        context.user_data['current_state'] = "start"
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def choose_trade_dir_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")
        context.user_data['trade_dir'] = query.data
        # Пока не работаем с короткими позициями - ставим здесь заглушку на тип трейда
        # Для покупки - всегда открытие, для продажи - всегда закрытие
        if query.data == Trade.ORDER_DIR_BUY:
            context.user_data['trade_type'] = Trade.ORDER_TYPE_OPEN
        else:
            context.user_data['trade_type'] = Trade.ORDER_TYPE_CLOSE
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


"""
async def choose_position_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        context.user_data['deal_id'] = query.data
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_portfolio_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        context.user_data['portfolio_id'] = query.data
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_portfolio_2_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        context.user_data['portfolio_id_2'] = query.data
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_exchange_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.CANCEL:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        context.user_data['exchange_id'] = query.data
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def enter_coin_pair(update: Update, context: CallbackContext):
    context.user_data['coin_pair'] = update.message.text
    return await bot_helpers.process_route(update, context)


async def enter_volume(update: Update, context: CallbackContext):
    try:
        volume = float(update.message.text)
        if volume <= 0:
            raise ValueError
        context.user_data['volume'] = float(update.message.text)
        return await bot_helpers.process_route(update, context)
    except ValueError:
        await update.message.reply_text("Введенные данные не являются корректным числом. Повторите ввод.",
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.kb_cancel)
        return context.user_data['current_state']
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def enter_rate(update: Update, context: CallbackContext):
    try:
        rate = float(update.message.text)
        if rate <= 0:
            raise ValueError
        context.user_data['rate'] = float(update.message.text)
        return await bot_helpers.process_route(update, context)
    except ValueError:
        await update.message.reply_text("Введенные данные не являются корректным числом. Повторите ввод.",
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.kb_cancel)
        return context.user_data['current_state']
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def enter_date(update: Update, context: CallbackContext):
    try:
        context.user_data['date'] = datetime.strptime(update.message.text, settings.DATETIME_FORMAT_TRADE)
        return await bot_helpers.process_route(update, context)
    except ValueError:
        await update.message.reply_text("Введенные данные не являются корректной датой. Повторите ввод",
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.kb_cancel)
        return context.user_data['current_state']
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def choose_confirmation_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == constants.NO:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END

"""





















# region =================================== Setup handlers ==================================
# def setup_handlers(application):
    # global bot_app
    # bot_app = application
    # application.add_handler(MessageHandler(filters.Regex(constants.MAN_POSITIONS), choose_desirable_menu))
    # application.add_handler(MessageHandler(filters.Regex(constants.ROOT_MENU), return_main_menu))
    # Диалог добавления и изменения позиции
    # application.add_handler(
    #     ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.ADD_POSITION), start_add_position),
    #                                       MessageHandler(filters.Regex(constants.MOD_POSITION), start_modify_position)],
    #                         states={
    #                             "choose_position_to_modify": [CallbackQueryHandler(choose_position_to_modify_callback)],
    #                             "enter_exchange": [CallbackQueryHandler(enter_exchange_callback)],
    #                             "enter_coin_pair": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position),
    #                                 MessageHandler(filters.TEXT, enter_coin_pair)],
    #                             "enter_volume": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position),
    #                                 MessageHandler(filters.TEXT, enter_volume)],
    #                             "enter_rate": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position),
    #                                 MessageHandler(filters.TEXT, enter_rate)],
    #                             "enter_date": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position),
    #                                 MessageHandler(filters.TEXT, enter_date)],
    #                             "enter_confirm_position": [
    #                                 CallbackQueryHandler(confirm_position_callback)],
    #                             },
    #                         fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position)]
    #                         )
    #    )
    # # Диалог удаления позиции
    # application.add_handler(
    #     ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.DEL_POSITION), start_del_position)],
    #                         states={
    #                             "enter_position_to_del": [CallbackQueryHandler(enter_position_callback)],
    #                             "enter_confirm_del_position": [CallbackQueryHandler(confirm_del_position_callback)],
    #                             },
    #                         fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position)]
    #                         )
    # )
    # # Диалог переноса позиции
    # application.add_handler(
    #     ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.MOVE_WHOLE_POSITION), start_move_position)],
    #                         states={
    #                             "choose_position_to_move": [CallbackQueryHandler(choose_position_to_move_callback)],
    #                             "enter_exchange": [CallbackQueryHandler(enter_exchange_move_to_callback)],
    #                             "enter_confirm_move_position": [CallbackQueryHandler(confirm_move_position_callback)],
    #                             },
    #                         fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_position)]
    #                         )
    # )
    # # Диалог загрузки сделок
    # application.add_handler(
    #     ConversationHandler(entry_points=[MessageHandler(filters.Regex(constants.LOAD_TRADES), start_load_trades)],
    #                         states={
    #                             "enter_exchange_to_load_trades": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
    #                                 MessageHandler(filters.TEXT, enter_exchange_to_load_trades)],
    #                             "enter_file_format": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
    #                                 MessageHandler(filters.TEXT, enter_file_format)],
    #                             "upload_file": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
    #                                 MessageHandler(filters.Document.ALL, upload_file)],
    #                             "load_trades": [
    #                                 MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1),
    #                                 MessageHandler(filters.TEXT, load_trades)],
    #                         },
    #                         fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_settings_l1)]
    #                         )
    #    )
    # application.add_handler(MessageHandler(filters.Regex(constants.REPORT_CONFIG), _report_config))
# endregion


# # region =================================== Добавление/редактирование позиции ==================================
# async def start_add_position(update: Update, context: CallbackContext):
#     try:
#         tg_user_id = update.effective_user.id
#         context.user_data['user'] = TelegramUser.get_django_user(tg_user_id)
#         context.user_data['operation'] = update.message.text
#         context.user_data['route'] = reg_man_position_routes.ROUTES[update.message.text]
#         context.user_data['current_state'] = "start"
#         return await bot_helpers.process_route(update, context)
#         #
#         #
#         #
#         # context.user_data['exchange'] = ""
#         # context.user_data['coin_pair'] = ""
#         # context.user_data['volume'] = ""
#         # context.user_data['rate'] = ""
#         # context.user_data['date'] = ""
#         #
#         # portfolios = await sync_to_async(UserPortfolio.objects.filter(user = context.user_data['user']))(tg_user_id)
#         # portfolios_count = await sync_to_async(len)(portfolios)
#         # if portfolios_count == 0:
#         #     msg = "Отсутствуют зарегистрированные портфели.\n" \
#         #           "Перейдите в раздел настроек и зарегистрируйте новый портфель"
#         #     await update.message.reply_text(msg,
#         #                                     parse_mode=ParseMode.HTML,
#         #                                     reply_markup=keyboards.kb_man_positions)
#         #     return ConversationHandler.END
#         # else:
#         #     arr_buttons = [InlineKeyboardButton(port.name, callback_data=port.name) for port in portfolios]
#         #     menu_buttons = keyboards.build_menu(arr_buttons, 4,
#         #                                         footer_buttons=[InlineKeyboardButton(constants.CANCEL,
#         #                                                                              callback_data=constants.CANCEL)])
#         #     reply_markup = InlineKeyboardMarkup(menu_buttons)
#         #     if update.message.text == constants.ADD_POSITION:
#         #         msg = "Регистрация новой позиции. Выберите биржу/кошелек."
#         #     else:
#         #         msg = "Внесение изменений в существующую позицию. Выберите биржу/кошелек."
#         #
#         #     await update.message.reply_text(msg,
#         #                                     parse_mode=ParseMode.HTML,
#         #                                     reply_markup=reply_markup)
#         #     return "enter_exchange"
#     except TimedOut:
#         return await bot_helpers.process_route(update, context, next_step="error")
#     except Exception as ex:
#         return await bot_helpers.process_route(update, context, next_step="error")
#
#
# async def start_modify_position(update: Update, context: CallbackContext):
#     try:
#         tg_user_id = update.message.from_user.id
#         context.user_data['position'] = ""
#         msg = "Выберите позицию для редактирования. "
#         # готовим inline-клавиатуру
#         coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
#         reply_inline = keyboards.get_coins_inline_kb(coins, 3, False)
#         await update.message.reply_text(msg,
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=reply_inline)
#         return "choose_position_to_modify"
#     except TimedOut:
#         await update.message.reply_text("Ошибка при обработке запроса: TimedOut", reply_markup=keyboards.kb_man_positions)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def choose_position_to_modify_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     try:
#         await query.answer()
#         if query.data == constants.CANCEL:
#             await query.edit_message_text(text="Редактирование отменено", parse_mode=ParseMode.HTML)
#             return ConversationHandler.END
#
#         context.user_data['position'] = query.data
#         msg = f"Подтверждаете для удаления позицию <b>{query.data}</b>? \n" \
#               "<b>ВНИМАНИЕ! ВМЕСТЕ С ПОЗИЦИЕЙ БУДУТ УДАЛЕНЫ И ВСЕ ТРЕЙДЫ!!!</b>?"
#         # готовим inline-клавиатуру
#         await query.edit_message_text(text=msg, parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_yes_no_inline)
#         return "enter_confirm_position"
#     except TimedOut:
#         await query.edit_message_text(text=f"Ошибка при обработке запроса: TimedOut", parse_mode=ParseMode.HTML)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
#
#
# async def enter_exchange_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     exchange = query.data
#     chat_id = await bot_helpers.extract_chat_id(query)
#
#     await query.answer()
#     if exchange == constants.CANCEL:
#         await query.edit_message_text(text=f"Возврат в основное меню")
#         return ConversationHandler.END
#     else:
#         try:
#             if exch_lib.is_active(exchange) is False:
#                 await query.edit_message_text(text="Биржа в настоящее время не активна. Выберите другую или отмените процесс.",
#                                               reply_markup=keyboards.kb_system_exchanges_inline)
#                 return "enter_exchange"
#             else:
#                 context.user_data['exchange'] = exchange
#                 await query.edit_message_text(text=f"Принято. Биржа {exchange}.")
#                 if chat_id != 0:
#                     await bot_app.bot.send_message(chat_id=chat_id,
#                                                    text=f"Введите торговую пару (например - BTC/USDT)",
#                                                    reply_markup=keyboards.kb_cancel)
#                     return "enter_coin_pair"
#                 else:
#                     logger.error("Странная ошибка, не доступен chat_id")
#                     return ConversationHandler.END
#         except Exception as ex:
#             await bot_helpers.log_error_edit_message(ex, query)
#             return ConversationHandler.END
#
#
# async def enter_coin_pair(update: Update, context: CallbackContext):
#     context.user_data['coin_pair'] = update.message.text
#     await update.message.reply_text("Введите объем позиции.",
#                                     parse_mode=ParseMode.HTML,
#                                     reply_markup=keyboards.kb_cancel)
#     return "enter_volume"
#
#
# async def enter_volume(update: Update, context: CallbackContext):
#     try:
#         context.user_data['volume'] = float(update.message.text)
#         await update.message.reply_text("Введите цену покупки", parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#         return "enter_rate"
#     except ValueError:
#         await update.message.reply_text("Введенные данные не являются корректным числом. Повторите ввод",
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#         return "enter_volume"
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def enter_rate(update: Update, context: CallbackContext):
#     try:
#         context.user_data['rate'] = float(update.message.text)
#         msg = f"Введите дату и время регистрации сделки в формате {settings.DATETIME_FORMAT_TRADE} " \
#               f"(сейчас - {datetime.now().strftime(settings.DATETIME_FORMAT_TRADE)})"
#         await update.message.reply_text(msg, parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#         return "enter_date"
#     except ValueError:
#         await update.message.reply_text("Введенные данные не являются корректным числом. Повторите ввод",
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#         return "rate"
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def enter_date(update: Update, context: CallbackContext):
#     try:
#         context.user_data['date'] = datetime.strptime(update.message.text, settings.DATETIME_FORMAT_TRADE)
#         msg = f"Проверьте введенные данные. Биржа: {context.user_data['exchange']}. " \
#               f"Пара: {context.user_data['coin_pair']} " \
#               f"Объем: {context.user_data['volume']}. " \
#               f"Курс покупки: {context.user_data['rate']}. " \
#               f"Дата совершения сделки: {context.user_data['date']}.  Все правильно?"
#         await update.message.reply_text(msg, parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_yes_no_inline)
#         return "enter_confirm_position"
#     except ValueError:
#         await update.message.reply_text("Введенные данные не являются корректной датой. Повторите ввод",
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=keyboards.kb_cancel)
#         return "enter_rate"
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def confirm_position_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     chat_id = await bot_helpers.extract_chat_id(query)
#     answer = query.data
#
#     await query.answer()
#     if answer == constants.NO:
#         await query.edit_message_text(text=f"Подтверждение не получено. Процесс отменен.")
#         return ConversationHandler.END
#     else:
#         tg_user_id = update.effective_user.id
#         if context.user_data['mode'] == constants.ADD_POSITION:
#             # создание новой позиции
#             msg = "Подтверждение получено. Создаем новую позицию."
#             # trade_logic.process_trade()
#             # result, exch = await sync_to_async(UserExchange.create_exchange_by_tguser)(
#             #                                         telegram_user_id=tg_user_id,
#             #                                         name=exch_name,
#             #                                         api_key=api_key,
#             #                                         sec_key=sec_key,
#             #                                         passwd=passwd)
#         else:
#             msg = "Подтверждение получено. Вносим изменение в существующую позицию."
#             # result, exch = await sync_to_async(UserExchange.find_exchange_for_tguser)(tg_user_id, exch_name)
#             # if result is True:
#             #     exch.api_key = api_key
#             #     exch.sec_key = sec_key
#             #     exch.passwd = passwd
#             # elif result is False:
#             #     logger.error(exch)
#             #     await update.message.reply_text(text=exch, reply_markup=keyboards.kb_settings_l1)
#             #     return ConversationHandler.END
#             # elif result is None and settings.DEBUG is True:
#             #     logger.error(exch)
#             #     await update.message.reply_text(text=exch, reply_markup=keyboards.kb_settings_l1)
#             #     return ConversationHandler.END
#             # else:
#             #     logger.error(exch)
#             #     return ConversationHandler.END
#
#         try:
#             await query.edit_message_text(text=msg)
#             # await sync_to_async(exch.save)()
#             if context.user_data['mode'] == constants.ADD_USER_EXCHANGE:
#                 msg = f"Регистрация новой позиции успешно завершена."
#             else:
#                 msg = f"Внесение изменений в позицию успешно завершено."
#             if chat_id != 0:
#                 await bot_app.bot.send_message(chat_id=chat_id, text=msg, reply_markup=keyboards.kb_man_positions)
#         except Exception as ex:
#             await bot_helpers.log_error_edit_message(ex, query)
#
#         return ConversationHandler.END
# # endregion
#
#
# # region =================================== Удаление позиции ===================================
# async def start_del_position(update: Update, context: CallbackContext):
#     try:
#         tg_user_id = update.effective_user.id
#         context.user_data['position'] = ""
#         msg = "Выберите позицию для удаления. " \
#               "<b>ВНИМАНИЕ! ВМЕСТЕ С ПОЗИЦИЕЙ БУДУТ УДАЛЕНЫ И ВСЕ ТРЕЙДЫ!!!</b>?"
#         # готовим inline-клавиатуру
#         coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
#         reply_inline = keyboards.get_coins_inline_kb(coins, 3, False)
#         await update.message.reply_text(msg,
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=reply_inline)
#         return "enter_position_to_del"
#     except TimedOut:
#         await update.message.reply_text("Ошибка при обработке запроса: TimedOut", reply_markup=keyboards.kb_man_positions)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def enter_position_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     try:
#         await query.answer()
#         if query.data == constants.CANCEL:
#             await query.edit_message_text(text="Удаление отменено", parse_mode=ParseMode.HTML)
#             return ConversationHandler.END
#
#         context.user_data['position'] = query.data
#         msg = f"Подтверждаете для удаления позицию <b>{query.data}</b>? \n" \
#               "<b>ВНИМАНИЕ! ВМЕСТЕ С ПОЗИЦИЕЙ БУДУТ УДАЛЕНЫ И ВСЕ ТРЕЙДЫ!!!</b>?"
#         # готовим inline-клавиатуру
#         await query.edit_message_text(text=msg, parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_yes_no_inline)
#         return "enter_confirm_del_position"
#     except TimedOut:
#         await query.edit_message_text(text=f"Ошибка при обработке запроса: TimedOut", parse_mode=ParseMode.HTML)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
#
#
# async def confirm_del_position_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     symbol = query.data
#     user_id = update.effective_user.id
#     chat_id = await bot_helpers.extract_chat_id(query)
#
#     try:
#         if symbol == constants.CANCEL:
#             await query.answer()
#             await query.edit_message_text(text=f"Возврат в основное меню")
#         else:
#             request = RMessageQueryPosition()
#             request.tg_user_id = user_id
#             request.tg_chat_id = chat_id
#             request.symbol = context.user_data['position']
#             request.action = RMessageQueryPosition.ACTION_DELETE
#             await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_POSITIONS, request.get_json())
#             await query.answer()
#             await query.edit_message_text(text=f"Удаление позиции {request.symbol}")
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#     return ConversationHandler.END
#
# # async def start_del_keys(update: Update, _):
# #     await update.message.reply_text("Удаление ключей. Далее будет предложено ввести биржу, ключи которой будут удалены.",
# #                                     parse_mode=ParseMode.HTML,
# #                                     reply_markup=keyboards.kb_cancel)
# #
# #     def builld_kb_exchanges(user_tg_id) -> ReplyKeyboardMarkup:
# #         exchs = UserExchange.get_exchanges_for_tguser(user_tg_id)
# #         keys = ()
# #         for exch in exchs:
# #             keys += (exch.name,)
# #         return ReplyKeyboardMarkup([keys, ('Отменить',)], resize_keyboard=True)
# #
# #     kb = await sync_to_async(builld_kb_exchanges)(update.effective_user.id)
# #     await update.message.reply_text("Выберите название биржи", parse_mode=ParseMode.HTML,
# #                                     reply_markup=kb)
# #     return "enter_exchange_to_del"
# #
# #
# # async def enter_exchange_to_del(update: Update, context: CallbackContext):
# #     context.user_data['exchange'] = update.message.text
# #     msg = f"Будут удалены ключи для биржи {update.message.text}."
# #     if len(update.message.text) < 3:
# #         msg = msg + "Очень короткое название. Вы уверены что все правильно?"
# #     else:
# #         msg = msg + ". Все правильно?"
# #
# #     await update.message.reply_text(msg, reply_markup=keyboards.kb_yes_no)
# #     # keyboard = [
# #     #     [
# #     #         InlineKeyboardButton("Удалить", callback_data='yes'),
# #     #         InlineKeyboardButton("Отменить", callback_data='no'),
# #     #     ],
# #     # ]
# #     # reply_markup = InlineKeyboardMarkup(keyboard)
# #     # # для версии 13.x
# #     # update.message.reply_text('Пожалуйста, выберите:', reply_markup=reply_markup)
# #
# #     # update.message.reply_text(msg, parse_mode=ParseMode.HTML,
# #     #                           reply_markup=keyboards.kb_yes_no)
# #     return "enter_confirm_del_keys"
# #
# #
# # async def enter_confirm_del_keys(update: Update, context: CallbackContext):
# #     if update.message.text != constants.YES:
# #         await update.message.reply_text("Подтверждение не получено. Процесс отменен.",
# #                                         parse_mode=ParseMode.HTML,
# #                                         reply_markup=keyboards.kb_settings_l1)
# #         return ConversationHandler.END
# #     else:
# #         result, exch_or_error = await sync_to_async(UserExchange.delete_exchange_by_tguser)(
# #                                         telegram_user_id=update.effective_user.id,
# #                                         name=context.user_data['exchange'],
# #                                         )
# #         if result is True:
# #             await update.message.reply_text(
# #                                 f"Удаление ключей для биржи {context.user_data['exchange']} успешно завершена.",
# #                                 parse_mode=ParseMode.HTML,
# #                                 reply_markup=keyboards.kb_settings_l1)
# #             msg = f"Удалены ключи. Telegram_user={update.effective_user.name}. Биржа={context.user_data['exchange']}"
# #             logger.info(msg)
# #         else:
# #             logger.error(exch_or_error)
# #             if settings.DEBUG is True and exch_or_error != "":
# #                 await update.message.reply_text(text=exch_or_error, reply_markup=keyboards.kb_settings_l1)
# #             else:
# #                 await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.kb_settings_l1)
# #         return ConversationHandler.END
# # endregion
#
#
# # region =================================== Перенос позиции ===================================
# async def start_move_position(update: Update, context: CallbackContext):
#     try:
#         tg_user_id = update.effective_user.id
#         context.user_data['position'] = ""
#         msg = "Выберите позицию для переноса. "
#         # готовим inline-клавиатуру
#         coins = await sync_to_async(reports_simple.get_open_positions_coin_for_tg_user)(tg_user_id)
#         reply_inline = keyboards.get_coins_inline_kb(coins, 3, False)
#         await update.message.reply_text(msg,
#                                         parse_mode=ParseMode.HTML,
#                                         reply_markup=reply_inline)
#         return "choose_position_to_move"
#     except TimedOut:
#         await update.message.reply_text("Ошибка при обработке запроса: TimedOut", reply_markup=keyboards.kb_man_positions)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_positions)
#         return ConversationHandler.END
#
#
# async def choose_position_to_move_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     try:
#         await query.answer()
#         if query.data == constants.CANCEL:
#             await query.edit_message_text(text="Перенос позиции отменен", parse_mode=ParseMode.HTML)
#             return ConversationHandler.END
#
#         context.user_data['position'] = query.data
#         msg = f"Выберите биржу/кошелек, на которую будет перенесена позиция"
#         # готовим inline-клавиатуру
#         tg_user_id = update.effective_user.id
#         kb_inline = await sync_to_async(keyboards.get_exchange_wallets_inline_kb)(tg_user_id=tg_user_id, n_cols=3)
#         await query.edit_message_text(text=msg, parse_mode=ParseMode.HTML, reply_markup=kb_inline)
#         return "enter_confirm_move_position"
#     except TimedOut:
#         await query.edit_message_text(text=f"Ошибка при обработке запроса: TimedOut", parse_mode=ParseMode.HTML)
#         return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
#
#
# async def enter_exchange_move_to_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     context.user_data['exchange_move_to'] = query.data
#     # user_id = update.effective_user.id
#     # chat_id = query.message.chat_id
#
#     try:
#         if query.data == constants.CANCEL:
#             await query.answer()
#             await query.edit_message_text(text=f"Возврат в основное меню")
#             return ConversationHandler.END
#         else:
#             msg = f"Перенос позиции {context.user_data['position']} на биржу/кошелек " \
#                   f"{context.user_data['exchange_move_to']}. Все правильно?"
#             await query.edit_message_text(text=msg, parse_mode=ParseMode.HTML, reply_markup=keyboards.kb_yes_no_inline)
#             return "enter_confirm_move_position"
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
#
#
# async def confirm_move_position_callback(update: Update, context: CallbackContext):
#     query = update.callback_query
#     symbol = query.data
#     user_id = update.effective_user.id
#     chat_id = await bot_helpers.extract_chat_id(query)
#
#     try:
#         if symbol == constants.CANCEL:
#             await query.answer()
#             await query.edit_message_text(text=f"Возврат в основное меню")
#             return ConversationHandler.END
#         else:
#             # request = RMessageQueryPosition()
#             # request.tg_user_id = user_id
#             # request.tg_chat_id = chat_id
#             # request.symbol = context.user_data['position']
#             # request.action = RMessageQueryPosition.ACTION_DELETE
#             # await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_POSITIONS, request.get_json())
#             await query.answer()
#             msg = f"Перенос позиции {context.user_data['position']} на биржу/кошелек " \
#                   f"{context.user_data['exchange_move_to']} выполнен."
#             await query.edit_message_text(text=msg)
#             return ConversationHandler.END
#     except Exception as ex:
#         await bot_helpers.log_error_edit_message(ex, query)
#         return ConversationHandler.END
# # endregion
