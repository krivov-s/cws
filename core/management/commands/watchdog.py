import os
import time

from django.conf import settings

# Устанавливаем имя лог-файла отдельно для данного модуля
settings.LOGGING['handlers']['file']['filename'] = settings.LOG_FILE_NAMES['watchdog']
from logging import config
config.dictConfig(settings.LOGGING)

from datetime import datetime
from sys import platform
from django.core.management.base import BaseCommand
from core.redis import redis_global as redis_server
from core.common.linux_signals import LinuxSignals
from telebot import TeleBot

import logging
logger = logging.getLogger(__name__)


class Command(LinuxSignals, BaseCommand):
    help = 'Монитор функционирования модулей cws'

    # def add_arguments(self, parser):
    #     parser.add_argument('interval', type=int, help=u'Интервал опроса в секундах')
    #     parser.add_argument('exchange', type=str, help=u'Наименование биржи')
    #     # необязательный аргумент
    #     parser.add_argument('-g', '--group', type=str, help=u'Наименование группы клиентов для опроса')

    def __init__(self):
        super(Command, self).__init__()
        self.interval = 15
        self.errcount = 5
        self.restartcount = 5
        self.bot = TeleBot(settings.BOT_API_KEY)

    def add_arguments(self, parser):
        parser.add_argument('-i', '--interval', type=int, help=u'Интервал опроса в секундах', default=15)
        parser.add_argument('-e', '--errcount', type=int, help=u'Кол-во ошибок для перезапуска сервиса', default=5)
        parser.add_argument('-r', '--restartcount', type=int, help=u'Предельное кол-во попыток перезапуска сервиса', default=5)

    def handle(self, *args, **options):
        if redis_server.is_system_state_running() is False:
            logger.info(redis_server.get_system_state_string())
            return
        else:
            logger.info(f"Запуск монитора функционирования модулей cws.")
            self.bot.send_message(settings.BOT_ADMIN_CHAT_ID, text="<b>Запущен монитор состояния системы</b>", parse_mode='html')

        try:
            self.interval = options['interval']
            self.errcount = options['errcount']
            self.restartcount = options['restartcount']
            if self.interval < 5:
                logger.error("Установка интервала опроса менее 5 секунд нецелесообразна!")
                return
            if self.restartcount < 0:
                logger.error("Некорректное значение кол-ва попыток перезапуска сервиса!")
                return
            last_watchdog_value = {}
            # начальная инициализация значений
            for watchdog_name in settings.REDIS_WATCHDOGS:
                dt = redis_server.get_watchdog(watchdog_name)
                dt = datetime.min if dt is None else dt
                record = {'last_mark': dt,
                          'errcount': 0,
                          'restartcount': 0}
                last_watchdog_value[watchdog_name] = record

            while True:
                if redis_server.is_system_state_running() is False or self.signal_exit is True:
                    logger.info(f"Получена команда на остановку")
                    break

                # Ждем таймаут перед опросом систем
                time.sleep(self.interval)

                report = f"Параметры запуска: Интервал опроса = {self.interval} сек. " \
                         f"Кол-во ошибок для перезапуска = {self.errcount} " \
                         f"Кол-во попыток перезапуска = {self.restartcount}\n\n"

                for watchdog_name in settings.REDIS_WATCHDOGS:
                    wd_time = redis_server.get_watchdog(watchdog_name)
                    record = last_watchdog_value[watchdog_name]
                    report_record = f"{watchdog_name:20}: "

                    if wd_time is None or wd_time <= record['last_mark']:
                        # Не произошло изменений: фиксируем ошибку
                        record['errcount'] += 1
                        logger.warning(f"{watchdog_name}: не обновился статус сервиса в redis! "
                                       f"Количество ошибок = {record['errcount']}")
                        report_record += f"FAILED last_mark = {record['last_mark']} " \
                                         f"errcount={record['errcount']} " \
                                         f"restartcount={record['restartcount']}\n"
                        if record['errcount'] >= self.errcount:
                            # Превышено установленное количество ошибок
                            logger.warning(f"{watchdog_name}: превышено предельное кол-во ошибок. "
                                           f"Пробуем перезапустить сервис")

                            if self.restartcount == 0 or record['restartcount'] <= self.restartcount:
                                record['restartcount'] = record['restartcount'] + 1
                                if platform == "linux" or platform == "linux2":
                                    cmd = settings.WATCHDOG_RESTART_COMMANDS[watchdog_name]
                                    if cmd != "":
                                        msg = f"<b>{watchdog_name}: перезапуск сервиса.</b>"
                                        self.bot.send_message(settings.BOT_ADMIN_CHAT_ID, text=msg, parse_mode='html')
                                        logger.info(f"{watchdog_name}: перезапуск сервиса. "
                                                    f"Попытка {record['restartcount']}. "
                                                    f"Комманда: {cmd}")
                                        ret = os.system(cmd)
                                        code = os.WEXITSTATUS(ret)
                                        logger.info(f"{watchdog_name}: код возврата команды: {code} / {code}")
                                        msg = f"{watchdog_name}: код возврата команды перезапуска: {code} / {code}"
                                        self.bot.send_message(settings.BOT_ADMIN_CHAT_ID, text=msg, parse_mode='html')
                                    else:
                                        logger.warning(f"{watchdog_name}: сервис предположительно не работает, "
                                                       f"команда перезапуска не установлена")
                                else:
                                    logger.warning(f"{watchdog_name}: перезапуск для {platform} не реализован")
                            else:
                                # Достигли предельного количества попыток перезапуска. Информируем администратора
                                err_str = f"<b>{watchdog_name}: не удалось перезапустить сервис.</b>\n" \
                                          f"last_mark = {record['last_mark']}\n" \
                                          f"errcount={record['errcount']}\n" \
                                          f"restartcount={record['restartcount']}"
                                self.bot.send_message(settings.BOT_ADMIN_CHAT_ID, text=err_str, parse_mode='html')
                                # Сбрасываем ошибки, зацикливаемся...
                                record['errcount'] = 0
                                record['restartcount'] = 0
                    else:
                        # Все в порядке, сервис работает. Обнуляем все метки.
                        record['last_mark'] = wd_time
                        record['errcount'] = 0
                        record['restartcount'] = 0
                        report_record += f"OK\n"

                    report += report_record
                    last_watchdog_value[watchdog_name] = record

                f = open(settings.WATCHDOG_FILE_NAME, "w")
                f.write(report)
                f.close()

                if redis_server.is_system_state_running() is False or self.signal_exit is True:
                    logger.info(f"Получена команда на остановку")
                    break

        except KeyboardInterrupt:
            logger.info(f"Получена команда на остановку от пользователя Ctrl-C")
        except Exception as ex:
            logger.error(ex)

        msg = "Работа монитора состояния системы остановлена."
        logger.info(msg)
        self.bot.send_message(settings.BOT_ADMIN_CHAT_ID, text=f"<b>{msg}</b>", parse_mode='html')
