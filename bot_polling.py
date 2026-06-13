import django
import os

from telegram import BotCommand, BotCommandScope
from telegram.error import BadRequest

# ================================================================
# Инициализируем модули django
# ================================================================
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
django.setup()
# ================================================================
from django.conf import settings
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['bot_polling']
from logging import config
config.dictConfig(settings.LOGGING)

import signal
from sys import platform
import time
import asyncio
import json
# import threading
# from asgiref.sync import async_to_sync
# Устанавливаем имя лог-файла отдельно для данного модуля

from tgbot import bot_global
from tgbot.bot_dispatcher import setup_handlers
from core.redis import redis_global as redis_server
from telegram.ext import Application
from telegram.constants import ParseMode
import common_lib.errors
from core.redis.redis_message_telegram import RMessageTelegram

bot_app: Application = None
task_monitor_redis: asyncio.Task = None

import logging
logger = logging.getLogger(__name__)


def setup_linux_signals():
    if platform == "linux" or platform == "linux2":
        logger.info("Платформа linux. Устанавливаем обработчики сигналов для выхода.")
        # signal.signal(signal.SIGINT, signal_exit)
        signal.signal(signal.SIGTERM, signal_exit)
        signal.signal(signal.SIGQUIT, signal_exit)

def signal_exit(sig, frame):
    global stop_processing
    logger.info(f'Получен сигнал на остановку: {sig}')
    stop_processing = True


async def bot_post_init(app: Application):
    global task_monitor_redis
    logger.debug(f"Bot post init started")
    if task_monitor_redis is None:
        task_monitor_redis = asyncio.create_task(monitor_redis())

    # await init_bot_commands()

    logger.debug(f"Bot post init completed")


async def init_bot_commands():
    # await bot_app.bot.delete_my_commands(scope=BotCommandScope(BotCommandScope.CHAT), language_code="en")

    await bot_app.bot.delete_my_commands(scope=BotCommandScope(BotCommandScope.ALL_PRIVATE_CHATS), language_code="ru")
    await bot_app.bot.delete_my_commands(scope=BotCommandScope(BotCommandScope.ALL_PRIVATE_CHATS))

    cmd3 = BotCommand("/settings", "User settings")
    cmd4 = BotCommand("/reports", "User reports")
    await bot_app.bot.set_my_commands(commands=[cmd3, cmd4],
                                      scope=BotCommandScope(BotCommandScope.ALL_PRIVATE_CHATS))

    cmd1 = BotCommand("/settings", "Настройки")
    cmd2 = BotCommand("/reports", "Отчеты")
    await bot_app.bot.set_my_commands([cmd1, cmd2],
                                      scope=BotCommandScope(BotCommandScope.ALL_PRIVATE_CHATS),
                                      language_code="ru")


async def bot_post_shutdown(app: Application):
    global task_monitor_redis
    logger.debug(f"Bot post shutdown started")
    if task_monitor_redis is not None:
        task_monitor_redis.cancel()
    logger.debug(f"Bot post shutdown completed")


async def _bot_send_long_message(chat_id: str, message: str, parse_mode: ParseMode):
    for x in range(0, len(message), settings.BOT_MAX_MESSAGE_LENGTH):
        await bot_app.bot.send_message(chat_id, message[x:x+settings.BOT_MAX_MESSAGE_LENGTH], parse_mode=parse_mode)


def start_bot():
    global bot_app
    try:
        bot_app = bot_global.create_bot_application(bot_post_init, bot_post_shutdown)
        setup_handlers(bot_app)
        # bot_app.run_webhook()
        # cmd1 = BotCommand("settings","XXX")
        # cmd2 = BotCommand("reports","YYY")
        # await bot_app.bot.set_my_commands(commands=[cmd1, cmd2])
        bot_app.run_polling()
        logger.info(f"start_bot: работа бота завершена штатно.")
    except KeyboardInterrupt:
        logger.info(f"start_bot: Получена команда на остановку (Ctrl-C)")
    except RuntimeError as ex:
        logger.error(ex, exc_info=True)
        logger.info(f"start_bot: работа бота завершена АВАРИЙНО.")
    except Exception as ex:
        logger.error(ex, exc_info=True)
        logger.info(f"start_bot: работа бота завершена АВАРИЙНО.")

    # if task_monitor_redis is not None:
    #     task_monitor_redis.cancel()
    # logger.info(f"Starting telegram bot polling")
    # bot_global.application.run_polling()


async def monitor_redis():
    global stop_processing
    try:
        logger.info(f"monitor_redis task started")
        keys_list = [
            # settings.REDIS_QUEUE_TG_POSITIONS,
            # settings.REDIS_NEW_TRADE_ARRIVED,
            settings.REDIS_QUEUE_SEND_MSG_TO_TG
        ]
        while True:
            redis_server.notify_watchdog(settings.REDIS_WATCHDOG_BOT)
            # Ждем нового сообщения в очереди, если не поступило - через секунду выходим по таймауту
            await asyncio.sleep(1)
            message = redis_server.server.brpop(keys_list, 1)
            if message is not None:
                str_queue_name = message[0].decode()
                byte_message_body = message[1].decode('utf-8')
                # message_body = json.loads(byte_message_body)
                if str_queue_name == settings.REDIS_QUEUE_SEND_MSG_TO_TG:
                    msg = RMessageTelegram()
                    msg.load_from_json(byte_message_body)
                    try:
                        if len(msg.file_path) > 0:
                            if len(msg.file_name) > 0:
                                await bot_app.bot.send_document(msg.tg_chat_id, msg.file_path, filename=msg.file_name)
                            else:
                                await bot_app.bot.send_document(msg.tg_chat_id, msg.file_path)
                        else:
                            if len(msg.message) > 0:
                                if len(msg.message) > settings.BOT_MAX_MESSAGE_LENGTH:
                                    await _bot_send_long_message(msg.tg_chat_id, msg.message, parse_mode=ParseMode.HTML)
                                else:
                                    await bot_app.bot.send_message(msg.tg_chat_id, msg.message, parse_mode=ParseMode.HTML)
                    except BadRequest as ex:
                        logger.error(f"Monitor redis: В телеграмм отправлен некорректный запрос: {ex}")
                else:
                    logger.error(f"Пришло сообщение от неизвестной очереди: {str_queue_name} => {byte_message_body}")

            if redis_server.is_system_state_running() is False:
                logger.info(f"Monitor redis: Получена общесистемная команда на остановку")
                stop_processing = True
                os.kill(os.getpid(), signal.CTRL_C_EVENT)
                break
    except KeyboardInterrupt:
        logger.info(f"Monitor redis: Получена команда на остановку Ctrl-C")
        stop_processing = True
        os.kill(os.getpid(), signal.CTRL_C_EVENT)
    except Exception as ex:
        stop_processing = True
        # logger.error(f"{ex}\n{common_lib.errors.full_stack()}")
        logger.error(ex, exc_info=True)
        os.kill(os.getpid(), signal.SIGINT)


# async def test_f(msg):
#     while True:
#         await asyncio.sleep(2)
#         print(msg)
#
#
# async def main():
#     task1 = asyncio.create_task(test_f('hello'))
#     task2 = asyncio.create_task(test_f('ВОРЛД'))
#     task3 = asyncio.create_task(start_bot())
#     await task1
#     await task2
#     await task3
#

# def terminate(signalNumber, frame):
#     """
#     Обработка завершения сервиса
#     """
#     logger.info("Получен сигнал на завершение работы.")
#     # bot_app.updater.__polling_task.cancel()
#     # logger.info("Все потоки завершились штатно. Выходим.")
#     sys.exit()
#

if __name__ == "__main__":
    if redis_server.is_system_state_running() is False:
        logger.info(redis_server.get_system_state_string())
        exit(0)
    else:
        # threading.Thread(target=monitor_redis_shutdown).start()
        # Обработка сигнала остановки от linux
        # signal.signal(signal.SIGTERM, terminate)
        # signal.signal(signal.SIGINT, terminate)
        start_bot()
        # asyncio.run(main())
# from telegram import Bot
# from telegram.ext import ApplicationBuilder
# from django.conf import settings

# updater = Updater(settings.BOT_API_KEY, use_context=True)
#
# setup_dispatcher(updater.dispatcher)

# bot = Bot(settings.BOT_API_KEY)
# bot_info = bot.get_me()
# bot_link = f"https://t.me/{bot_info['username']}"
#
# print(f"Polling of '{bot_link}' has started")
# # it is really useful to send '👋' emoji to developer
# # when you run local test
# # bot.send_message(text='👋', chat_id=480840630)
#
# updater.start_polling()
# updater.idle()

# async def monitor_redis_shutdown():
#     # ToDo: Проверить как это отработает в Linux, в Windows - жестко убивает процесс, именно как kill, не SIGINT
#     while True:
#         if redis_server.is_system_state_running() is False:
#             logger.info(f"Получена общестсемная команда на остановку")
#             # Ждем 5 секунд
#             await asyncio.sleep(2)
#             os.kill(os.getpid(), signal.SIGINT)
#             break
#         else:
#             await asyncio.sleep(2)
#
