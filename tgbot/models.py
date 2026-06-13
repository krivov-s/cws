from django.db import models
from django.contrib.auth.models import User
# from django.conf import settings

import logging
logger = logging.getLogger(__name__)


class TelegramUser(models.Model):
    """
    Класс пользователя Телеграм - ссылается на стандартного пользователя django
    """
    user = models.ForeignKey(to=User, on_delete=models.CASCADE, null=False)
    # id пользователя в телеграм
    telegram_id = models.CharField(max_length=48, help_text="id пользователя в телеграмм", null=False, unique=True)
    # если это не групповой чат - то id чата == id пользователя
    chat_id = models.CharField(max_length=48,
                               help_text="id чата в телеграмм, в котором происходит общение с ботом", null=False)

    class Meta:
        verbose_name = "Пользователь Телеграмм"

    def __str__(self):
        if self.user is not None:
            return self.user.username
        else:
            return "Новый пользователь"

    def __repr__(self):
        if self.user is not None:
            return f"Телеграм-пользователь для системного {self.user.username}"
        else:
            return "Новый пользователь"

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)

    # =======================================================================================
    # Сервисные статические методы для поиска
    # =======================================================================================
    @staticmethod
    def get_telegram_user(telegram_user_id: str):
        try:
            return TelegramUser.objects.get(telegram_id=telegram_user_id)
        except TelegramUser.DoesNotExist as e:
            raise Exception(f"Пользователь с telegram_id = {telegram_user_id} не существует: {e}")
        except Exception as e:
            raise Exception(f"Ошибка при поиске пользователя по telegram_id: {e}")

    @staticmethod
    def find_telegram_user(telegram_user_id):
        """
        Поиск зарегистрированного Telegram - пользователя по его id в телеграм
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: tuple (find result: Boolean or None, user: TelegramUser or error_string: string)
        """
        try:
            u = TelegramUser.objects.get(telegram_id=telegram_user_id)
            return True, u
        except TelegramUser.DoesNotExist as e:
            return False, f"Пользователь с telegram_id = {telegram_user_id} не существует: {e}"
        except Exception as e:
            err = f"Ошибка при поиске пользователя по telegram_id: {e}"
            # logger.error(err)
            return None, err

    @staticmethod
    def get_django_user(telegram_user_id):
        try:
            subquery = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
            return User.objects.get(id__in=subquery)
        except TelegramUser.DoesNotExist as e:
            raise Exception(f"Пользователь с telegram_id = {telegram_user_id} не существует: {e}")
        except Exception as e:
            raise Exception(f"Ошибка при поиске пользователя по telegram_id: {e}")

    @staticmethod
    def find_django_user(telegram_user_id) -> ():
        """
        Поиск django пользователя по наличию у него id в телеграм
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: tuple (find result: Boolean or None, user: User or error_string: string)
        """
        try:
            subquery = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
            u = User.objects.get(id__in=subquery)
            return True, u
        except User.DoesNotExist as e:
            return False, f"Пользователь django у которого есть telegram_id = {telegram_user_id} не найден: {e}"
        except Exception as e:
            err = f"Ошибка при поиске пользователя django по наличию telegram_id: {e}"
            # logger.error(err)
            return None, err

    @staticmethod
    def find_telegram_user_by_django_user_name(user_name: str) -> ():
        """
        Поиск зарегистрированного Telegram - пользователя по системному имени в django
        :param user_name: имя пользователя в django
        :return: tuple (find result: Boolean or None, user: TelegramUser or error_string: string)
        """
        try:
            dj_user = User.objects.get(username=user_name)
            tg_user = TelegramUser.objects.get(user_id=dj_user.id)
            return True, tg_user
        except User.DoesNotExist as e:
            return False, f"Системный пользователь с именем = {user_name} не существует: {e}"
        except TelegramUser.DoesNotExist as e:
            return False, f"Пользователь с именем = {user_name} не зарегистрирован в telegram: {e}"
        except Exception as e:
            err = f"Ошибка при поиске пользователя по имени пользователя: {e}"
            return None, err

    @staticmethod
    def find_telegram_user_by_django_user_id(user_id) -> ():
        """
        Поиск зарегистрированного Telegram - пользователя по id пользователя в django
        :param user_id: id пользователя в django
        :return: tuple (find result: Boolean or None, user: TelegramUser or error_string: string)
        """
        try:
            dj_user = User.objects.get(id=user_id)
            tg_user = TelegramUser.objects.get(user_id=dj_user.id)
            return True, tg_user
        except User.DoesNotExist as e:
            return False, f"Системный пользователь с id = {user_id} не существует: {e}"
        except TelegramUser.DoesNotExist as e:
            return False, f"Пользователь с именем = {user_id} не зарегистрирован в telegram: {e}"
        except Exception as e:
            err = f"Ошибка при поиске пользователя по id пользователя: {e}"
            return None, err
