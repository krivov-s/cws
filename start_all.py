import os
import sys
from sys import platform
import django
import signal
from subprocess import Popen
import time
# import sys

# ================================================================
# Инициализируем модули django
# ================================================================
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
django.setup()

from django.conf import settings
from core.redis import redis_global as redis_server

import logging
logger = logging.getLogger(__name__)

# bot_polling: Popen
# redis_worker: Popen
query_deals: Popen
stream_quotes: Popen
price_scanner: Popen


def signal_exit(sig, frame):
    logger.info(f'Получен сигнал на остановку: {sig}')
    stop_all_processes()
    sys.exit(0)


def check_stop_process(proc: Popen, name: str) -> None:
    if proc is not None and proc.poll() is None:
        logger.info(f"Принудительно останавливаем {name}")
        proc.send_signal(signal.CTRL_C_EVENT)
    else:
        logger.info(f"{name} уже остановлен.")


def ensure_running(proc: Popen, name: str) -> None:
    if proc is None or proc.poll() is not None:
        raise Exception(f"Ошибка запуска процесса {name}!")
    else:
        logger.info(f"Запущен процесс {name}")


def main():
    global price_scanner, query_deals, stream_quotes
    logger.info("Запуск процессов сервиса cws")
    if redis_server.is_system_state_running() is False:
        logger.error(redis_server.get_system_state_string())
        exit(0)

    # Запускаем все необходимые процессы

    try:
        # bot_polling = None
        # redis_worker = None
        query_deals = None
        stream_quotes = None
        price_scanner = None

        if platform == "linux" or platform == "linux2":
            logger.info("Платформа linux. Устанавливаем обработчики сигналов для выхода.")
            # signal.signal(signal.SIGINT, signal_exit)
            signal.signal(signal.SIGTERM, signal_exit)
            signal.signal(signal.SIGQUIT, signal_exit)

        start_all_processes()

        while True:
            if redis_server.is_system_state_running() is False:
                logger.info("Получен общесистемный сигнал на завершение работы")
                # Ждем 3 секунды, чтобы те кто могут - зами завершили работу по общесистемному сигналу
                time.sleep(3)
                # Теперь проверяем, кто не смог - прибиваем принудительно
                # print("Sending signal ctrl-c to subprocesses")
                stop_all_processes()
                break
            else:
                time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Exeption: Завершение работы по ctrl-c")
        time.sleep(1)
        stop_all_processes()
        exit(0)
    except Exception as ex:
        logger.error(f"Exception: Аварийное завершение работы: {ex}")
        time.sleep(1)
        stop_all_processes()
        exit(1)

    # proc1 = subprocess.run('dir', capture_output=True, shell=True, text=True)
    # print(proc1.stdout)
    #
    # proc2 = subprocess.Popen('dir', shell=True)
    # poll = proc2.poll()
    # if poll is None:
    #     print("alive")
    # p_polling = subprocess.Popen("python bot_polling.py", shell=True)
    #
    # while True:
    #     if redis_server.is_system_state_running() is False:
    #         p_polling.send_signal(signal.SIGINT)
    #     else:
    #         time.sleep(2)

    # subprocess.run(["python", "manage.py", "ccxt_query_deals --user=ccxt_worker --passwd=ccxt_worker"])


def start_all_processes():
    global bot_polling, price_scanner, query_deals, redis_worker, stream_quotes
    manage_py = str(settings.BASE_DIR.joinpath('manage.py'))
    # bot_command = f"python {str(settings.BASE_DIR.joinpath('bot_polling.py'))}"
    # redis_command = f"python {manage_py} redis_worker"
    query_command = f"python {manage_py} query_deals --interval=30"
    quotes_command = f"python {manage_py} stream_quotes --exchanges=binance,okx,bybit --rebuild_interval=1 --rebuild_on_start=True"
    scanner_command = f"python {manage_py} price_scanner"
    # bot_polling = Popen(bot_command, shell=True)
    # ensure_running(bot_polling, "bot_polling")
    # redis_worker = Popen(redis_command, shell=True)
    # ensure_running(redis_worker, "redis_worker")
    query_deals = Popen(query_command, shell=True)
    ensure_running(query_deals, "query_deals")
    stream_quotes = Popen(quotes_command, shell=True)
    ensure_running(stream_quotes, "stream_quotes")
    price_scanner = Popen(scanner_command, shell=True)
    ensure_running(price_scanner, "price_scanner")


def stop_all_processes():
    # if bot_polling is not None:
    #     check_stop_process(bot_polling, 'bot_polling')
    # if redis_worker is not None:
    #     check_stop_process(redis_worker, 'redis_worker')
    if query_deals is not None:
        check_stop_process(query_deals, 'query_deals')
    if stream_quotes is not None:
        check_stop_process(stream_quotes, 'stream_quotes')
    if price_scanner is not None:
        check_stop_process(price_scanner, 'price_scanner')


if __name__ == "__main__":
    main()
