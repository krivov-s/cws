from django.urls import reverse
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
# from cws.celery import app
# from celery import shared_task
#
# from tgbot.models import TelegramUser
#
# import logging
# logger = logging.getLogger(__name__)
#
# @shared_task()
# def do_constantly():
#     # print("Sheduled task is done")
#     print("start with django")
#     f = open('test.man', 'a', encoding="utf-8")
#     f.write("Тестовая запись в файл \n")
#     f.close()
#     res,user = TelegramUser.find_telegram_user(1)
#     logger.info(f"Sheduled task is done. Result={res}, user={user}")
#
# from multiprocessing import freeze_support
# from rocketry import Rocketry
# from rocketry.conds import every
# from rocketry.args import Config

# @sheduler.setup()
# def set_config(config=Config()):
#     config.silence_task_prerun = True
#     config.silence_task_logging = True
#     config.silence_cond_check = True

# sheduler = Rocketry()


# @sheduler.task(every('10 seconds'))
# def do_constantly():
#     print("Sheduled task is done")
#     # logger.info("Sheduled task is done")
#
#
# sheduler.task(every('10 seconds'), command="python testTasks.py")
#
# if __name__ == '__main':
#     # freeze_support()
#     sheduler.run()