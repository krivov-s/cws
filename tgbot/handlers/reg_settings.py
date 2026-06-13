import datetime
import os
from asgiref.sync import sync_to_async
from telegram.ext import Application
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.constants import ParseMode
from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext, CallbackQueryHandler  # Updater, CommandHandler
from django.conf import settings
from django.db.models.query import IntegrityError
from common_lib import errors
from core.models import UserExchange
from core.models import UserPortfolio
import core.common.constants as constants
from core.common import data_loader as data_loader
from tgbot.models import TelegramUser
from tgbot import bot_helpers
import tgbot.bot_keyboards as keyboards
from core.reports import simple as reports_simple
# Здесь прописаны все маршруты диалогов
import tgbot.handlers.reg_settings_routes as settings_routes
from tgbot.bot_helpers import translate as _T   # TODO: Везде импортировать
from locales.langs import get_all_translations as _T_ALL    # TODO: Везде импортировать
# from tgbot.bot_helpers import translate_str as _t_str  # IMPORT
from locales.ids import Words  # IMPORT
# from django.db.models.query import QuerySet
# import core.common.exch_lib as exch_lib
# from telegram import InlineKeyboardButton, InlineKeyboardMarkup
# from common_lib import errors
# from django.conf import settings
# from django.db import transaction
# from tgbot.models import TelegramUser
# from django.contrib.auth.models import User
import logging
logger = logging.getLogger(__name__)


def setup_handlers(application):
    application.add_handler(MessageHandler(filters.Text(_T_ALL(Words.SETTINGS)), choose_desirable_menu))
    application.add_handler(MessageHandler(filters.Text(_T_ALL(Words.ROOT_MENU)), return_main_menu))
    # Диалог добавления и изменения биржи/портфеля
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.EXCHANGES)), start_choose_operation),
                                          MessageHandler(filters.Text(_T_ALL(Words.PORTFOLIOS)), start_choose_operation)],
                            states={
                                "choose_operation": [CallbackQueryHandler(choose_operation_callback)],
                                "choose_exchange": [CallbackQueryHandler(choose_exchange_portfolio_callback)],
                                "choose_portfolio": [CallbackQueryHandler(choose_exchange_portfolio_callback)],
                                "choose_default_portfolio": [CallbackQueryHandler(choose_default_portfolio_callback)],
                                "choose_system_exchange": [CallbackQueryHandler(choose_system_exchange_callback)],
                                "enter_name": [MessageHandler(filters.TEXT, enter_name)],
                                "enter_api_key": [
                                    MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.TEXT, enter_api_key)],
                                "enter_sec_key": [
                                    MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.TEXT, enter_sec_key)],
                                "enter_password": [
                                    MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.TEXT, enter_password)],
                                "enter_confirm_reg_keys": [
                                    MessageHandler(filters.Text(_T_ALL(Words.NO)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.TEXT, enter_confirm_reg_keys)],
                                "choose_confirm_del": [CallbackQueryHandler(choose_confitm_del_callback)],
                            },
                            fallbacks=[MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1)]
                            )
       )
    # Диалог загрузки сделок
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.LOAD_TRADES)), start_load_trades)],
                            states={
                                "choose_exchange": [CallbackQueryHandler(choose_exchange_portfolio_callback)],
                                "choose_file_format": [CallbackQueryHandler(choose_file_format_callback)],
                                "upload_file": [
                                    MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.Document.ALL, upload_file)],
                                "load_trades": [
                                    MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1),
                                    MessageHandler(filters.TEXT, load_trades)],
                            },
                            fallbacks=[MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_dialog_menu_settings_l1)]
                            )
       )
    application.add_handler(MessageHandler(filters.Text(_T_ALL(Words.REPORT_CONFIG)), _report_config))


async def choose_desirable_menu(update: Update, _):
    await update.message.reply_text(text=_T(update, Words.MENU_CHOICE), reply_markup=keyboards.settings_l1.buttons(update))


async def return_main_menu(update: Update, _):
    await update.message.reply_text(text=_T(update, Words.MENU_RETURN), reply_markup=keyboards.root.buttons(update))


# region =================================== Добавление/редактирование биржи/портфеля ==================================
async def start_choose_operation(update: Update, context: CallbackContext):
    # Сюда попадаем после нажатия стартовой кнопки (Биржи или Портфели)
    context.user_data['object_type'] = update.message.text
    await update.message.reply_text(_T(update, Words.WHAT_DO), parse_mode=ParseMode.HTML,
                                    reply_markup=keyboards.crud_inline.inline(update))
    return "choose_operation"


async def choose_operation_callback(update: Update, context: CallbackContext):
    # -----------------------------------------------------
    # Здесь начинаются все развилки и задается общий режим
    # -----------------------------------------------------
    query = update.callback_query
    try:
        await query.answer()
        if query.data == Words.CANCEL.name:
            await query.edit_message_text(text=f"{_T(update, Words.CANCEL)}")
            return ConversationHandler.END
        # 1. Сначала определяем, по какому диалогу идем.
        object_type = context.user_data['object_type']
        operation = query.data
        context.user_data['operation'] = operation
        context.user_data['route'] = settings_routes.ROUTES[object_type][operation]
        context.user_data['current_state'] = "start"
        return await bot_helpers.process_route(update, context)
    except KeyError as ex:
        await bot_helpers.log_error_edit_message(ex, query)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_system_exchange_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        await query.answer()
        if query.data == Words.CANCEL.name:
            return await bot_helpers.process_route(update, context, "cancel")
        context.user_data['name'] = query.data
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def enter_name(update: Update, context: CallbackContext):
    try:
        if update.message.text == Words.CANCEL.name:
            return await bot_helpers.process_route(update, context, "cancel")

        # Сохраняем в контекст введенное наименование (биржи или портфеля)
        context.user_data['name'] = update.message.text
        # current_state = context.user_data['current_state']
        # route = context.user_data['route']
        if await bot_helpers.get_next_route_step(context) == ConversationHandler.END:
            # Следующего шага нет - создаем/сохраняем объект
            if context.user_data['operation'] == Words.ADD.name:
                if context.user_data['object_type'] == Words.EXCHANGES.name:
                    context.user_data['object'] = UserExchange()
                else:
                    context.user_data['object'] = UserPortfolio()
                context.user_data['object'].user = await sync_to_async(TelegramUser.get_django_user)(update.effective_user.id)
            elif context.user_data['operation'] == Words.DEL.name:
                raise Exception(_T(update, Words.ROUTE_ERROR))
            context.user_data['object'].name = update.message.text
            await sync_to_async(context.user_data['object'].save)()
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_settings_l1)
        return ConversationHandler.END


async def choose_confitm_del_callback(update: Update, context: CallbackContext):
    query = update.callback_query

    try:
        await query.answer()
        if query.data == Words.NO.name:
            return await bot_helpers.process_route(update, context, "cancel")
        obj = context.user_data['object']

        def _del(o) -> str:
            try:
                o.delete()
                return ""
            except IntegrityError as ex:
                logger.error(ex)
                if settings.DEBUG:
                    return str(ex)
                else:
                    logger.error(ex)
                    return _T(update, Words.DELETE_ERROR)    # НЕ ПРОВЕРЯЛ ЕЩЁ НЕ ПРОВЕРЯЛ ЕЩЁ НЕ ПРОВЕРЯЛ ЕЩЁ НЕ ПРОВЕРЯЛ ЕЩЁ
            except Exception as ex:
                if settings.DEBUG:
                    return str(ex)
                else:
                    logger.error(ex)
                    return errors.ask_admin
        err_msg = await sync_to_async(_del)(obj)
        if err_msg != "":
            raise Exception(err_msg)
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_exchange_portfolio_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    object_id = query.data

    try:
        await query.answer()
        if object_id == Words.CANCEL.name:
            return await bot_helpers.process_route(update, context, "cancel")
        if context.user_data['object_type'] == Words.EXCHANGES.name:
            context.user_data['object'] = await UserExchange.objects.aget(id=object_id)
        else:
            context.user_data['object'] = await UserPortfolio.objects.aget(id=object_id)
        context.user_data['name'] = context.user_data['object'].name
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def choose_default_portfolio_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    object_id = query.data
    try:
        await query.answer()
        if object_id == Words.CANCEL.name:
            return await bot_helpers.process_route(update, context, next_step="cancel")
        context.user_data['default_portfolio_id'] = object_id
        msg = await _build_confirm_save_exch_msg(update, context, False)
        return await bot_helpers.process_route(update, context, next_step_message=msg)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def enter_api_key(update: Update, context: CallbackContext):
    if update.message.text == Words.CANCEL.name:
        return await bot_helpers.process_route(update, context, next_step="cancel")
    context.user_data['api_key'] = update.message.text
    return await bot_helpers.process_route(update, context)


async def enter_sec_key(update: Update, context: CallbackContext):
    if update.message.text == Words.CANCEL.name:
        return await bot_helpers.process_route(update, context, next_step="cancel")
    context.user_data['sec_key'] = update.message.text
    return await bot_helpers.process_route(update, context)


async def enter_password(update: Update, context: CallbackContext):
    if update.message.text == Words.CANCEL.name:
        return await bot_helpers.process_route(update, context, next_step="cancel")

    if update.message.text == "-":
        context.user_data['password'] = ""
    else:
        context.user_data['password'] = update.message.text

    # Проверяем наличие портфеля, создаем портфель по-умолчанию если нужно
    # Метод создаем чтобы не вызывать несколько раз sync_to_async
    def check_create_portfolio(default_portfolio_name: str) -> bool:
        """
        Проверяет наличие портфелей у пользователя. Если нет - создает по-умолчанию.
        :param default_portfolio_name:
        :return: True если создан портфель по-умолчанию, False - если уже существует хотя бы один портфель
        """
        portfolios = UserPortfolio.get_portfolios_for_tguser(update.effective_user.id)
        port_count = portfolios.count()
        if port_count == 0:
            pf = UserPortfolio()
            pf.name = _T(update, Words.BASE_PORTFOLIO) #TODO: Не проверял
            pf.user = TelegramUser.get_django_user(update.effective_user.id)
            pf.save()
            context.user_data['default_portfolio_id'] = pf.id
            return True
        else:
            return False

    new_portfolio = await sync_to_async(check_create_portfolio)(_T(update, Words.BASE_PORTFOLIO)) #TODO: Не проверял
    if new_portfolio is True:
        # Отправляем диалог по ветке "cancel" - сразу же на подтверждение
        msg = await _build_confirm_save_exch_msg(update, context, True)
        return await bot_helpers.process_route(update, context, next_step="cancel", next_step_message=msg)
    else:
        return await bot_helpers.process_route(update, context, next_step="next_state")


async def _build_confirm_save_exch_msg(update, context, new_portfolio):
    msg = f"{_T(update, Words.CHECK_DATA)} {context.user_data['name']}. " \
          f"api_key: {context.user_data['api_key']} " \
          f"secret_key: {context.user_data['sec_key']}."
    if context.user_data['password'] == "":
        msg = msg + _T(update, Words.PASSWORD_NO)
    else:
        msg = msg + _T(update, Words.PASSWORD) + context.user_data['password'] + ". "
    if new_portfolio is True:
        msg = msg + f"{_T(update, Words.DEFAULT_PORTFOLIO)}"
    msg = msg + _T(update, Words.IS_CORRECT)
    return msg


async def enter_confirm_reg_keys(update: Update, context: CallbackContext):
    try:
        if update.message.text != _T(update, Words.YES):
            return await bot_helpers.process_route(update, context,
                                                   next_step="cancel",
                                                   next_step_message=_T(update, Words.NOT_CONFIRMED))
        else:
            tg_user_id = update.effective_user.id
            exch_name = context.user_data['name']
            api_key = context.user_data['api_key']
            sec_key = context.user_data['sec_key']
            passwd = context.user_data['password']
            default_portfolio_id = context.user_data['default_portfolio_id']
            # Для проверки устанавливаем длину ключа не менее 5 символов, чтобы не запускать сканирование на "левых" ключах
            is_active = True if len(api_key) > 5 and len(sec_key) > 5 else False
            if context.user_data['operation'] == Words.ADD.name:
                # создание новой биржи
                await sync_to_async(UserExchange.create_exchange_by_tguser)(
                    telegram_user_id=tg_user_id,
                    name=exch_name,
                    api_key=api_key,
                    sec_key=sec_key,
                    passwd=passwd,
                    default_portfolio_id=default_portfolio_id,
                    is_active=is_active,
                    last_sync=datetime.datetime.now(datetime.timezone.utc))
            else:
                # редактирование существующей биржи
                result, exch = await sync_to_async(UserExchange.find_exchange_for_tguser)(tg_user_id, exch_name)

                if result is True:
                    exch.api_key = api_key
                    exch.sec_key = sec_key
                    exch.passwd = passwd
                    exch.default_portfolio_id = default_portfolio_id
                    exch.is_active = is_active
                elif result is False:
                    logger.error(exch)
                    await update.message.reply_text(text=exch, reply_markup=keyboards.settings_l1.buttons(update))
                    return ConversationHandler.END
                elif result is None and settings.DEBUG is True:
                    logger.error(exch)
                    await update.message.reply_text(text=exch, reply_markup=keyboards.settings_l1.buttons(update))
                    return ConversationHandler.END
                else:
                    logger.error(exch)
                    return ConversationHandler.END
                await sync_to_async(exch.save)()

        if context.user_data['operation'] == Words.ADD.name:
            msg = f"{_T(update, Words.REGKEYS_START)} {context.user_data['name']} {_T(update, Words.REGKEYS_END)}"
        else:
            msg = f"{_T(update, Words.REGKEYS_REPLACE)} {context.user_data['name']} {_T(update, Words.REGKEYS_END)}"

        if is_active is True:
            msg += _T(update, Words.REGKEYS_ACTIVE)
        else:
            msg += _T(update, Words.REGKEYS_NO_ACTIVE)

        return await bot_helpers.process_route(update, context, next_step_message=msg)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.settings_l1.buttons(update))
        return ConversationHandler.END
# endregion


# region =================================== Загрузка сделок ===================================
async def start_load_trades(update: Update, context: CallbackContext):
    try:
        # context.user_data['mode'] = update.message.text
        context.user_data['route'] = settings_routes.ROUTES[_T(update, Words.LOAD_TRADES)]
        context.user_data['current_state'] = "start"
        context.user_data['object_type'] = Words.EXCHANGES.name
        return await bot_helpers.process_route(update, context)
    except KeyError as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.settings_l1.buttons(update))
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.settings_l1.buttons(update))
        return ConversationHandler.END


async def choose_file_format_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    try:
        file_format = query.data
        await query.answer()

        if file_format == Words.CANCEL.name:
            return await bot_helpers.process_route(update, context, next_step="cancel")

        context.user_data['file_format'] = file_format
        if file_format == Words.FILE_FORMAT_GENERAL.name:
            msg = _T(update, Words.FILE_FORMAT_INSTRUCTIONS)
        elif file_format == Words.FILE_FORMAT_BYBIT.name:
            msg = _T(update, Words.FILE_FORMAT_INSTRUCTIONS_BYBIT)
        else:
            await query.edit_message_text(text=f"{_T(update, Words.FILE_FORMAT_ERROR)}",
                                          reply_markup=keyboards.file_formats_and_cancel_inline.inline(update))
            return "choose_file_format"

        chat_id = update.effective_chat.id
        await query.edit_message_text(text=f"{_T(update, Words.FILE_DOWNLOAD)}"
                                           f"{_T(update, Words.FILE_FORMAT_TYPE)} {context.user_data['file_format']}")
        await bot_helpers.send_long_message(context.bot, chat_id, msg, ParseMode.HTML, keyboards.settings_l1.buttons(update))
        await context.bot.send_message(chat_id=chat_id,
                                       text=_T(update, Words.DOWNLOAD_CHOOSE),
                                       reply_markup=keyboards.cancel.buttons(update))
        return await bot_helpers.process_route(update, context, send_message=False)
    except Exception as ex:
        await bot_helpers.log_error_edit_message(ex, query)
        return ConversationHandler.END


async def upload_file(update: Update, context: CallbackContext):
    try:
        file_id = update.message.document.file_id
        file_name = settings.TMP_PATH.joinpath(file_id)
        # new_file = await bot_app.bot.get_file(file_id)
        new_file = await context.bot.get_file(file_id)
        file_path = await new_file.download_to_drive(file_name)
        context.user_data['file_path'] = str(file_path)
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        logger.error(ex)
        if settings.DEBUG is True:
            await update.message.reply_text(text=str(ex), reply_markup=keyboards.settings_l1.buttons(update))
        else:
            await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.settings_l1.buttons(update))
        return ConversationHandler.END


async def load_trades(update: Update, context: CallbackContext):
    file_path = ""
    try:
        tg_user_id = update.effective_user.id
        # exch = context.user_data['object']
        file_format = context.user_data['file_format']
        file_path = context.user_data['file_path']
        exch = None
        if update.message.text != Words.YES.name:
            return await bot_helpers.process_route(update, context, next_step="cancel")
        else:
            try:
                await update.message.reply_text(
                                    _T(update, Words.LOAD_TRADES_WORKING),
                                    parse_mode=ParseMode.HTML,
                                    reply_markup=ReplyKeyboardRemove())
                msg = f"{_T(update, Words.LOAD_TRADES_READY)}"
                if file_format == Words.FILE_FORMAT_GENERAL.name:
                    await sync_to_async(data_loader.load_deals_general)(file_path, exch=exch, tg_user_id=str(tg_user_id))
                elif file_format == Words.FILE_FORMAT_BYBIT.name:
                    await sync_to_async(data_loader.load_deals_bybit)(file_path, exch=None, tg_user_id=str(tg_user_id))
                else:
                    msg = f"{_T(update, Words.LOAD_TRADES_UNKNOWN)}"
                await update.message.reply_text(
                                    msg,
                                    parse_mode=ParseMode.HTML,
                                    reply_markup=keyboards.settings_l1.buttons(update))
            except Exception as ex:
                await bot_helpers.log_error_reply_message(ex, update, keyboards.settings_l1.buttons(update))
    finally:
        # В любом случае удаляем полученный файл, дабы не захламлять папки
        if file_path != "":
            try:
                os.remove(file_path)
            except Exception:
                pass
        return ConversationHandler.END


# endregion


# region =================================== Служебные методы ===================================
async def cancel_dialog_menu_settings_l1(update: Update, context: CallbackContext):
    await update.message.reply_text(text=_T(update, Words.PROCESS_STOP), reply_markup=keyboards.settings_l1.buttons(update))
    return ConversationHandler.END


async def _report_config(update: Update, context: CallbackContext):
    rep = f"{_T(update, Words.TELEGRAM)} {update.effective_user.name}. id = {update.effective_user.id}. chat_id = {update.effective_chat.id}\n"

    try:
        report = await sync_to_async(reports_simple.report_config)(update.effective_user.id)
        await update.message.reply_text(text=report, reply_markup=keyboards.settings_l1.buttons(update), parse_mode=ParseMode.HTML)
    except Exception as ex:
        if settings.DEBUG is True:
            await update.message.reply_text(text=str(ex), reply_markup=keyboards.settings_l1.buttons(update))
        else:
            await update.message.reply_text(text=errors.ask_admin, reply_markup=keyboards.settings_l1.buttons(update))

    return ConversationHandler.END
# endregion
"""ПОДВЕДЕНИЕ ИТОГОВ"""
"""
В принципе перевеод раздела настроек полностью завершен к сожалению из за моего отсутствия на 2 недели перевод стопарнеться, 
но т.к. я теперь знаю как обращаться с этим кодом дальнейший перевод и дебаг быстро завершиться. Единственная проблема -
это кнопка Configuration Report.
"""
# todo: раскомментить строки в bot.py 133,135,136,3151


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
