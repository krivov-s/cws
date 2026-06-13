# import os
# from celery import Celery
# from celery.schedules import crontab
#
# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cws.settings')
# app = Celery("cws")
# app.config_from_object("django.conf:settings", namespace="CELERY")
# app.autodiscover_tasks()
#
#
# @app.task
# def debug_task():
#     f = open('c:\\projects\\crypto\\cws\\test.man', 'a', encoding="utf-8")
#     f.write("Тестовая запись в файл \n")
#     f.close()
#     # print(f'Request: {self.request!r}')


# app.conf.beat_schedule = {
#     'debug-every-10-seconds': {
#         'task': 'core.tasks.do_constantly',
#         'schedule': 10.0,
#         # 'args': (16, 16)
#     },
#     # Executes every Monday morning at 7:30 a.m.
#     'add-every-monday-morning': {
#         'task': 'cws.celery.debug_task',
#         'schedule': 5.0,
#         # 'schedule': crontab(hour=7, minute=30, day_of_week=1),
#         # 'args': (16, 16),
#     },
# }

# @app.on_after_configure.connect
# def setup_periodic_tasks(sender, **kwargs):
#     # Calls test('hello') every 10 seconds.
#     sender.add_periodic_task(10.0, test.s('hello'), name='add every 10')
#
#     # Calls test('world') every 30 seconds
#     sender.add_periodic_task(30.0, test.s('world'), expires=10)
#
#     # Executes every Monday morning at 7:30 a.m.
#     sender.add_periodic_task(
#         crontab(hour=7, minute=30, day_of_week=1),
#         test.s('Happy Mondays!'),
#     )
#

