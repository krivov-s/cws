from datetime import datetime  # , timezone
from asgiref.sync import sync_to_async
from telegram.constants import ParseMode
from telegram import Update  # , InlineKeyboardButton, InlineKeyboardMarkup     # , ReplyKeyboardRemove     # ReplyKeyboardMarkup,
from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext, CallbackQueryHandler  # Updater, CommandHandler,
from django.conf import settings
from core.common import constants as constants
from core.models import UserWallet
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
from tgbot.models import TelegramUser
import tgbot.handlers.reg_man_deposit_routes as reg_man_deposit_routes
# from core.models import Trade

import logging
logger = logging.getLogger(__name__)


def setup_handlers(application):
    application.add_handler(MessageHandler(filters.Regex(constants.MAN_DEPOSIT), choose_desirable_menu))
    application.add_handler(MessageHandler(filters.Regex(constants.ROOT_MENU), return_main_menu))

    # Универсальный диалог
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text([constants.DO_DEPOSIT,
                                                                       constants.DO_WITHDRAWAL]), start_conversation)],
                            states={
                                "enter_wallet": [
                                    MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_deposit),
                                    MessageHandler(filters.TEXT, enter_wallet)],
                                "enter_volume": [
                                    MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_deposit),
                                    MessageHandler(filters.TEXT, enter_volume)],
                                "choose_deal": [CallbackQueryHandler(choose_deal_callback)],
                                },
                            fallbacks=[MessageHandler(filters.Regex(constants.CANCEL), cancel_dialog_menu_man_deposit)]
                            )
       )


async def choose_desirable_menu(update: Update, _):
    await update.message.reply_text(text="Выберите в меню нужный пункт", reply_markup=keyboards.kb_man_deposit)


async def return_main_menu(update: Update, _):
    await update.message.reply_text(text="Возврат в главное меню", reply_markup=keyboards.kb_root)


async def cancel_dialog_menu_man_deposit(update: Update, context: CallbackContext):
    await update.message.reply_text(text="Отмена.", reply_markup=keyboards.kb_man_deposit)
    return ConversationHandler.END


async def start_conversation(update: Update, context: CallbackContext):
    try:
        tg_user_id = update.effective_user.id
        context.user_data['user'] = await sync_to_async(TelegramUser.get_django_user)(tg_user_id)
        context.user_data['operation'] = update.message.text
        context.user_data['route'] = reg_man_deposit_routes.ROUTES[update.message.text]
        context.user_data['current_state'] = "start"
        return await bot_helpers.process_route(update, context)
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END


async def enter_wallet(update: Update, context: CallbackContext):
    try:
        # def find_wallet():
        #     return UserWallet.objects.select_related('coin')\
        #                              .filter(coin__ticker=update.message.text,
        #                                      user=context.user_data['user']).first()
        #
        # wallet = await sync_to_async(find_wallet)()
        context.user_data['wallet'] = update.message.text
        # Если кошелек пользователя для этой монеты не найден - он будет создан
        return await bot_helpers.process_route(update, context)
        # if wallet is None:
        #     await update.message.reply_text(f"У вас отсутствует кошелек для монеты {update.message.text}. Повторите ввод")
        #     return context.user_data['current_state']
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END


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
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END


async def choose_deal_callback(update: Update, context: CallbackContext):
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

