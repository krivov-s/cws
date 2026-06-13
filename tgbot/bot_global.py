# from telegram import Bot
from telegram.ext import ApplicationBuilder
from telegram.ext import Application
# import asyncio
# import sys
from django.conf import settings
import logging
import tgbot.bot_dispatcher as bot_dispatcher
logger = logging.getLogger(__name__)

def create_bot_application(post_init_fn=None, post_shutdown_fn=None) -> Application:  # setup_handlers=False
    # global bot
    if post_init_fn is not None:
        app = ApplicationBuilder().token(settings.BOT_API_KEY).post_init(post_init_fn).post_shutdown(post_shutdown_fn)  # .build()
    else:
        app = ApplicationBuilder().token(settings.BOT_API_KEY)  # .build()

    app = app.pool_timeout(settings.BOT_TIMEOUTS).connect_timeout(settings.BOT_TIMEOUTS)\
             .read_timeout(settings.BOT_TIMEOUTS).write_timeout(settings.BOT_TIMEOUTS).build()

    return app

    # if setup_handlers is True:
    #     bot_dispatcher.setup_handlers(app)

# async def test_f(msg):
#     i = 0
#     while True:
#         i += 1
#         await asyncio.sleep(2)
#         print(f"{i}. {msg}")
#
# async def bot_post_init(app: Application):
#     print(f"Bot post init: {app}")
#     task1 = asyncio.create_task(test_f('hello'))
#     # await task1
#     print(f"Bot post init completed")
#
#     while True:
#         await asyncio.sleep(2)
#         print(msg)

# try:
#     application = ApplicationBuilder().token(settings.BOT_API_KEY).post_init(bot_post_init).build()
#     bot_dispatcher.setup_handlers(application)
#     bot = application.bot
#     # setup_dispatcher(application)
#     # bot_info = application.bot.get_me()
#     # bot_link = f"https://t.me/{bot_info['username']}"
# except Exception as ex:
#     logger.error(f"Ошибка подключения к telegram: {ex}")
#     sys.exit(1)

# try:
#     bot = Bot(settings.BOT_API_KEY)
#     bot_info = bot.get_me()
#     bot_user_name = bot_info["username"]
#     bot_link = f"https://t.me/{bot_info['username']}"
# except Exception as ex:
#     logger.error(f"Ошибка подключения к telegram: {ex}")
#     sys.exit(1)



# from telebot import TeleBot
# import logging
# logger = logging.getLogger(__name__)
#
# # Объявление переменной бота
# bot = TeleBot(settings.BOT_API_KEY, threaded=False)
# logger.info("Создан экземпляр бота TeleBot")
#
