from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.db import transaction
from tgbot.models import TelegramUser
from core.models import UserProfile
from datetime import datetime, timezone
# from django.core.exceptions import PermissionDenied

import logging
logger = logging.getLogger(__name__)


class NotAuthorized(Exception):
    def __init__(self, *args):
        if args:
            self.message = args[0]
        else:
            self.message = None

    def __str__(self):
        if self.message:
            return f"User is not authorized: {self.message}"
        else:
            return "User is not authorized"


class PaymentRequired(Exception):
    def __init__(self, *args):
        if args:
            self.message = args[0]
        else:
            self.message = None

    def __str__(self):
        if self.message:
            return f"Payed period has finished, new payment required: {self.message}"
        else:
            return "Payed period has finished, new payment required."


def check_create_user(name, password, telegram_id=0, chat_id=0, force_create=True):
    """
    Метод проверки наличия пользователя в django.
    Если пользователь найден - проверяется корректность пароля. Если ошибка - возврат.
    Если пользователь отсутствует - он создается.
    Если заданы параметры для telegram - создается запись TelegramUser
    :param name: имя пользователя
    :param password: пароль
    :param telegram_id: id пользователя в телеграм
    :param chat_id: id чата в телеграм (в простом чате, не групповом, совпадает с id пользователя)
    :param force_create: пытаться создавать пользователя, если он отсутствует
    :return: bool, str (успешно/ошибка, system_user/сообщение об ошибке)
    """
    res_val = False
    res_msg = ""
    do_create_user = False
    do_create_tg_user = False
    try:
        # 1. Проверяем наличие пользователя и корректный пароль в django
        system_user = authenticate(username=name, password=password)
        if system_user is None:
            # Пользователь не найден или аутентификация не прошла
            if force_create is False:
                return False, f"Не удалось аутентифицировать пользователя с именем {name}"
            else:
                do_create_user = force_create

        # Мы здесь или если системный пользователь существует и авторизация пройдена,
        # или нужно создавать нового системного пользователя.
        if telegram_id > 0:
            # 2. Проверяем наличие пользователя TelegramUser
            res, msg_or_user = TelegramUser.find_telegram_user(telegram_id)
            if res is None or res is False:
                if force_create is False:
                    return False, f"Отсутствует пользователь TelegramUser с telegram_id = {telegram_id}"
                else:
                    do_create_tg_user = force_create

        # 3. По итогам проверки выполняем создание тех, кого нет.
        if do_create_user is True or do_create_tg_user is True:
            # Регистрация пользователя внутри транзакции
            with transaction.atomic():
                if do_create_user is True:
                    # Создание и сохранение пользователя в БД
                    system_user = User.objects.create_user(name, '', password)
                if do_create_tg_user is True:
                    if telegram_id == 0:
                        return False, "Невозможно создать пользователя TelegramUser если не был передан telegram_id"
                    else:
                        TelegramUser.objects.create(user=system_user, telegram_id=telegram_id, chat_id=chat_id)
        # else:
        #     res_msg = f"Не удалось аутентифицировать пользователя с именем {name}"

        # 4. Аутентификация/создание пользователя прошла успешно
        res_val = True
        res_msg = system_user
    except Exception as e:
        res_msg = f"Ошибка проверки пользователя: {e}"
        logger.error(e, exc_info=True)
    finally:
        return res_val, res_msg


import django.db.models.fields.related
async def auth_tg_user_async(telegram_id: int) -> TelegramUser:
    """
    Проверяет наличие доступа к системе у пользователя с заданным telegram_id.
    Если пользователь существует, но установленная в профиле дата валидности превышена - считаем что доступа нет.
    :param telegram_id:
    :return: TelegramUser или NotAuthorized exception
    """
    tguser: TelegramUser = await TelegramUser.objects.select_related('user', 'user__userprofile').filter(telegram_id=telegram_id).afirst()
    if tguser is not None:
        if hasattr(tguser.user, "userprofile") is False:
            # Если профиль пользователя отсутствует - создаем его
            tmp = await sync_to_async(UserProfile.create_new_profile)(tguser.user)
        valid_to_date = tguser.user.userprofile.valid_to
        now_time = datetime.now(timezone.utc)
        if now_time <= valid_to_date:
            return tguser
        else:
            raise PaymentRequired()

    raise NotAuthorized()
