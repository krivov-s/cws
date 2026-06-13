from django.core.management.base import BaseCommand
from django.conf import settings
# from telebot import TeleBot
# from tgbot.bot_global import bot

import logging
logger = logging.getLogger(__name__)

# Объявление переменной бота
# bot = TeleBot(settings.TELEGRAM_BOT_API_KEY, threaded=False)

# Название класса обязательно - "Command"
class Command(BaseCommand):
  	# Используется как описание команды обычно
    help = 'Implemented to Django application telegram bot setup command'

    def handle(self, *args, **kwargs):
        logger.info("Запуск telebot polling")
        # bot.enable_save_next_step_handlers(delay=2) # Сохранение обработчиков
        # bot.load_next_step_handlers()				# Загрузка обработчиков
        # bot.infinity_polling()						# Бесконечный цикл бота