from django.core.management.base import BaseCommand
from django.conf import settings
from time import sleep
import logging
logger = logging.getLogger(__name__)

# Название класса обязательно - "Command"
class Command(BaseCommand):
  	# Используется как описание команды обычно
    help = 'Тестовый класс для проверки команд. В перспективе - загрузчик данных'

    def handle(self, *args, **kwargs):
        # print("Работает data_loader")
        logger.info("Получен сигнал на начало работы.")
        sleep(10)
        logger.info("Получен сигнал на завершение работы.")
        # print("data_loader завершается")
