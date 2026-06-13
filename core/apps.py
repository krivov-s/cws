from django.apps import AppConfig
# import core.redis
import logging
logger = logging.getLogger(__name__)


# Модуль на основе библиотеки Rocketry для выполнения параллельных задач
# from core import tasks
class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        # Запуск планировщика задача Rocketry
        # tasks.sheduler.run()
        pass

# @sheduler.task(every('10 seconds'), execution="thread")
# def do_constantly():
#     logger.info("Sheduled task is done")
