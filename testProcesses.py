import os
import subprocess
import signal
import time
import django

import logging
logger = logging.getLogger(__name__)

# ================================================================
# Инициализируем модули django
# ================================================================
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
django.setup()
# ================================================================

from core.redis import redis_global as redis_server

if redis_server.is_system_state_running() is False:
    print(redis_server.get_system_state_string())
    exit()

bot_polling = subprocess.Popen('python C:\\projects\\cws\\bot_polling.py', shell=True)
redis_worker = subprocess.Popen('python C:\\projects\\cws\\manage.py redis_worker', shell=True)

try:
    while True:
        if redis_server.is_system_state_running() is False:
            print("Получен общесистемный сигнал на завершение работы")
            # Ждем 3 секунды, чтобы те кто могут - зами завершили работу по общесистемному сигналу
            time.sleep(3)
            # Теперь проверяем, кто не смог - прибиваем принудительно
            print("Sending signal ctrl-c to subprocesses")
            if bot_polling.poll() is None:
                bot_polling.send_signal(signal.CTRL_C_EVENT)
                # print("Ctrl-c to bot_polling sent")
            if redis_worker.poll() is None:
                redis_worker.send_signal(signal.CTRL_C_EVENT)
                # print("Ctrl-c to redis_worker sent")
            # bot_polling.communicate()
            break
        else:
            time.sleep(1)
except KeyboardInterrupt:
    time.sleep(1)
    if bot_polling.poll() is None:
        bot_polling.send_signal(signal.CTRL_C_EVENT)
    if redis_worker.poll() is None:
        redis_worker.send_signal(signal.CTRL_C_EVENT)
    # bot_polling.communicate()
    # redis_worker.communicate()
    print("Завершение работы по ctrl-c")
except Exception as ex:
    time.sleep(1)
    if bot_polling.poll() is None:
        bot_polling.send_signal(signal.CTRL_C_EVENT)
    if redis_worker.poll() is None:
        redis_worker.send_signal(signal.CTRL_C_EVENT)
    print(f"Аварийное завершение работы: {ex}")

# proc1 = subprocess.run('dir', capture_output=True, shell=True, text=True)
# print(proc1.stdout)
#
# proc2 = subprocess.Popen('dir', shell=True)
# poll = proc2.poll()
# if poll is None:
#     print("alive")

exit()

