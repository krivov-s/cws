from asgiref.sync import sync_to_async  # , async_to_sync
from telegram.constants import ParseMode
from telegram import Update, ReplyKeyboardRemove   # ReplyKeyboardMarkup,
from telegram.ext import MessageHandler, ConversationHandler, filters, CallbackContext   # Updater, CommandHandler,
from django.conf import settings
from common_lib import errors
from common_lib import security
from common_lib.security import NotAuthorized
# from tgbot.models import TelegramUser
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
from tgbot.bot_helpers import translate as _T               # TODO: Везде импортировать
from locales.ids import Words                               # TODO: Везде импортировать
from locales.langs import get_all_translations as _T_ALL    # TODO: Везде импортировать
# from locales.locale import t_id, t_str
# from telegram import Bot
# from django.db import transaction
# from django.contrib.auth.models import User
# from tgbot.bot_helpers import translate_str as _t_str  # IMPORT
import logging
logger = logging.getLogger(__name__)

bot_app = None


# buttons = ['Start', 'Settings', 'Back']
# markup = ReplyKeyboardMarkup.from_column(buttons)
# ...
# MessageHandler(Filters.text(buttons), callback_method)

def setup_handlers(application):
    global bot_app
    bot_app = application
    # application.add_handler(MessageHandler(filters.Regex('Регистрируемся'), start_registration))
    application.add_handler(
        ConversationHandler(entry_points=[MessageHandler(filters.Text(_T_ALL(Words.DO_REGISTER)),
                                                         start_registration)],
                            states={
                                "enter_name": [MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_reg_dialog),
                                               MessageHandler(filters.TEXT, enter_user_name)],
                                "enter_pass": [MessageHandler(filters.Text(_T_ALL(Words.CANCEL)), cancel_reg_dialog),
                                               MessageHandler(filters.TEXT, enter_user_pass)],
                            },
                            fallbacks=[MessageHandler(filters.Regex(keyboards.CANCEL), cancel_reg_dialog)]
                            )
        )
    application.add_handler(MessageHandler(filters.Text(_T_ALL(Words.BYE)),
                                           lambda update, context: update.message.reply_text(
                                                                                text=_T(update, Words.BYE),
                                                                                reply_markup=ReplyKeyboardRemove())))


async def start_new_chat(update: Update, context: CallbackContext):
    # Проверяем наличие данных пользователя, если новый - начинаем диалог регистрации, если старый - приветствуем
    try:
        tguser = await security.auth_tg_user_async(update.effective_user.id)
        await update.message.reply_text(text=f"{_T(update, Words.HELLO)}, {tguser.user.username}!",
                                        reply_markup=keyboards.root.buttons(update))
    except security.NotAuthorized:
        await update.message.reply_text(text=_T(update, Words.GREET_NEW_USER),
                                        reply_markup=keyboards.root_new_user.buttons(update))
    except security.PaymentRequired:
        msg = f"{_T(update, Words.TG_USER)} {update.effective_user.name}: " \
              f"{_T(update, Words.PAYMENT_REQUIRED)}"
        logger.warning(msg)
        await update.message.reply_text(text=msg,
                                        reply_markup=keyboards.root_payment.buttons(update))
    except Exception as ex:
        logger.error(ex)
        if settings.DEBUG is True:
            await update.message.reply_text(text=str(ex),
                                            reply_markup=ReplyKeyboardRemove())
        else:
            await update.message.reply_text(text=_T(update, errors.ask_admin),
                                            reply_markup=ReplyKeyboardRemove())


async def start_registration(update: Update, context: CallbackContext):
    try:
        tguser = await security.auth_tg_user_async(update.effective_user.id)
        await update.message.reply_text(f"{tguser.user.username}, {_T(update, Words.ALREADY_REGISTERED)}",
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.root.buttons(update))
        return ConversationHandler.END
    except NotAuthorized:
        await update.message.reply_text(_T(update, Words.REG_ENTER_NAME),
                                        parse_mode=ParseMode.HTML,
                                        reply_markup=keyboards.cancel.buttons(update))
        return "enter_name"
    except Exception as ex:
        logger.error(ex)
        if settings.DEBUG is True:
            await update.message.reply_text(text=str(ex),
                                            reply_markup=ReplyKeyboardRemove())
        else:
            await update.message.reply_text(text=_T(update, errors.ask_admin),
                                            reply_markup=ReplyKeyboardRemove())

    # exists, user_or_error = await sync_to_async(TelegramUser.find_telegram_user)(update.effective_user.id)
    # if exists is True:
    #     await update.message.reply_text(f"{user_or_error.user.username}, вы уже зарегистрированы",
    #                                     parse_mode=ParseMode.HTML,
    #                                     reply_markup=keyboards.kb_root)
    #     return ConversationHandler.END
    # else:
    #     await update.message.reply_text("Регистрация. Укажите имя пользователя",
    #                                     parse_mode=ParseMode.HTML,
    #                                     reply_markup=keyboards.kb_cancel)
    #     return "enter_name"


async def enter_user_name(update: Update, context: CallbackContext):
    context.user_data['name'] = update.message.text
    await update.message.reply_text(text=_T(update, Words.REG_ENTER_PASS), reply_markup=keyboards.cancel.buttons(update))
    return "enter_pass"


async def enter_user_pass(update: Update, context: CallbackContext):
    user_pass = update.message.text
    res_val, msg_or_user = await sync_to_async(security.check_create_user)(name=context.user_data['name'],
                                                                           password=user_pass,
                                                                           telegram_id=update.effective_user.id,
                                                                           chat_id=update.message.chat.id,
                                                                           force_create=True)
    if res_val is True:
        await update.message.reply_text(
            text=f'{_T(update, Words.REG_SUCCESS)} login={context.user_data["name"]} pass={user_pass}',
            reply_markup=keyboards.kb_root)
    else:
        if settings.DEBUG is True and msg_or_user != "":
            await update.message.reply_text(text=msg_or_user,
                                            reply_markup=keyboards.root_new_user.buttons(update))
        else:
            await update.message.reply_text(text=errors.ask_admin,
                                            reply_markup=keyboards.root_new_user.buttons(update))

    return ConversationHandler.END


async def bye_message(update: Update, context: CallbackContext):
    await update.message.reply_text(text=_T(update, Words.BYE), reply_markup=ReplyKeyboardRemove())


async def cancel_reg_dialog(update: Update, context: CallbackContext):
    await update.message.reply_text(text=_T(update, Words.REG_INTERRUPT), reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END
