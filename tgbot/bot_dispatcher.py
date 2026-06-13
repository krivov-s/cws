# from telegram import Bot
# Telegram event handlers
import sys

from telegram import Update,  ReplyKeyboardRemove
from telegram.constants import ParseMode
from telegram.ext import Updater, CommandHandler, MessageHandler, ConversationHandler,CallbackQueryHandler, CallbackContext
from django.conf import settings
# В модуле bot_global создается и хранится экземпляр бота
# from tgbot.bot_global import bot
# В папке handlers лежат обработчики событий
from tgbot.handlers import reg_user
from tgbot.handlers import reg_settings
from tgbot.handlers import reg_queries
from tgbot.handlers import reg_man_positions
from tgbot.handlers import reg_man_deposit
from core.redis.redis_global import server as redis_server


# ======================================================================================================================
# Формирование карты обработчиков сообщений
# ======================================================================================================================
def setup_handlers(application):
    # Устанавливаем точку начала работы бота
    application.add_handler(CommandHandler("start", reg_user.start_new_chat))
    # Регистрируем все обработчики из модуля reg_user (в соответствии с логикой модуля, поэтому и функция внутри модуля)
    reg_user.setup_handlers(application)
    reg_queries.setup_handlers(application)
    reg_settings.setup_handlers(application)
    reg_man_positions.setup_handlers(application)
    reg_man_deposit.setup_handlers(application)

    application.add_handler(CommandHandler("terminate", send_stop_signal))


async def send_stop_signal(update: Update, context: CallbackContext):
    redis_server.publish('system','stop')
    await update.message.reply_text(f"Сигнал stop отправле в канал system сервера redis.",
                              parse_mode=ParseMode.HTML,
                              reply_markup=ReplyKeyboardRemove())
    # todo: понять, а можно ли в принципе остановить программно сервер django?
    # sys.exit(0)


# # ======================================================================================================================
# # Первый раз при загрузке этого модуля идет вызов setup_dispatcher, который формирует карту обработчиков сообщений
# # ======================================================================================================================
# n_workers = 0 if settings.DEBUG else 4
# setup_dispatcher(Dispatcher(bot, update_queue=None, workers=n_workers, use_context=True))
# # ======================================================================================================================
