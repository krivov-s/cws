from django.db import models
from django.db.models import UniqueConstraint
from django.db.models.query import QuerySet
from django.contrib.auth.models import User
# from django.conf import settings
from tgbot.models import TelegramUser
from core.models import UserPortfolio
# import datetime
# from crum import get_current_user

import logging
logger = logging.getLogger(__name__)


class UserExchange(models.Model):
    # Константы
    # TYPE_EXCHANGE = 'exchange'
    # TYPE_PORTFOLIO = 'portfolio'
    # TYPE_EXCHANGES = [
    #     (TYPE_PORTFOLIO, 'Портфель'),
    #     (TYPE_EXCHANGE, 'Биржа')
    # ]
    # Атрибуты класса
    name = models.CharField(max_length=64, verbose_name="Наименование")
    """
    Наименование биржи. Если это одно из зарегистрированных имен в settings.SUPPORTED_EXCHANGES - 
    тогда будет работать вся автоматизация, если нет - возможны ошибки. Нужно потестить.
    """
    user = models.ForeignKey(to=User, related_name='user_exchanges_user', on_delete=models.CASCADE, null=False,
                             verbose_name="Пользователь")
    default_portfolio = models.ForeignKey(to=UserPortfolio, related_name='user_portfolios_user',
                                          on_delete=models.RESTRICT, null=False, verbose_name="Портфель по-умолчанию")
    comment = models.CharField(max_length=255, verbose_name="Комментарий")
    api_key = models.CharField(max_length=255, blank=False, verbose_name="API key")
    sec_key = models.CharField(max_length=255, blank=False, verbose_name="Secret key")
    passwd = models.CharField(max_length=255, blank=True, verbose_name="Пароль от ключа")
    is_active = models.BooleanField(null=False, default=False, unique=False, verbose_name="Активна")
    hostname = models.CharField(max_length=255, blank=True, verbose_name="Сайт")
    last_sync_time = models.DateTimeField(null=True, blank=True, default=None,
                                          verbose_name="Дата и время последней синхронизации")
    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Биржа"
        constraints = [
            UniqueConstraint(fields=['user_id', 'name'], name='Уникальная запись биржи пользователя'),
        ]

    def __str__(self):
        if self.pk is not None:
            s_name = f"Биржа "
        else:
            s_name = "Новая биржа "
        if len(self.name) > 0:
            s_name += self.name
        if self.user is not None:
            s_name += f":{self.user.username}"
        return s_name

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)

    @staticmethod
    def get_exchanges_for_tguser(telegram_user_id: int) -> QuerySet:
        """
        Возвращает список записей о биржах для Telegram - пользователя по его id в телеграм
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: query
        """
        # try:
        qry1 = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
        return UserExchange.objects.filter(user__in=qry1)
        # except Exception as e:
        #     err = f"Ошибка при поиске биржи для пользователя по telegram_id: {e}"
        #     logger.error(err)
        #     return None

    @staticmethod
    def get_exchange_for_tguser(telegram_user_id, name):
        ret, exch = UserExchange.find_exchange_for_tguser(telegram_user_id, name)
        if ret is False or ret is None:
            raise Exception(exch)

        return exch

    @staticmethod
    def find_exchange_for_tguser(telegram_user_id, name):
        """
        Поиск записи о бирже для Telegram - пользователя по его id в телеграм
        :param telegram_user_id: идентификатор пользователя в telegram
        :param name: название биржи
        :return: tuple (find result: Boolean or None, exch: UserExchange or error_string: string)
        """
        try:
            qry1 = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
            exch = UserExchange.objects.get(user__in=qry1, name=name)
            return True, exch
        except UserExchange.DoesNotExist:
            return False, f"Запись о ключах бирижи {name} для пользователя telegram_id={telegram_user_id} не найдена"
        except Exception as e:
            err = f"Ошибка при поиске биржи для пользователя по telegram_id: {e}"
            logger.error(err)
            return None, err

    @staticmethod
    def find_exchange_for_user(user_id, name):
        """
        Поиск записи о бирже для django - пользователя
        :param user_id: идентификатор пользователя в django
        :param name: название биржи
        :return: tuple (find result: Boolean or None, exch: UserExchange or error_string: string)
        """
        try:
            exch = UserExchange.objects.get(user_id=user_id, name=name)
            return True, exch
        except UserExchange.DoesNotExist as e:
            return False, f"Биржа для пользователя с id = {user_id} с именем {name} не существует: {e}"
        except Exception as e:
            err = f"Ошибка при поиске биржи по имени и id пользователя: {e}"
            logger.error(err)
            return None, err

    @staticmethod
    def create_exchange_by_tguser(telegram_user_id, name, api_key, sec_key, passwd, default_portfolio_id, is_active, last_sync):
        """
        Создание биржи для пользователя с заданным telegram_id
        :param telegram_user_id: id пользователя в telegram
        :param name: Имя биржи - одно из предопределенных в settings.EXCHANGE_LIST
        :param api_key: api_key
        :param sec_key: sec_key
        :param passwd: пароль на ключ (опционально, зависит от биржи)
        :param default_portfolio_id: id портфеля по-умолчанию для биржи
        :return: UserExchange
        """
        exists, user_or_error = UserExchange.find_exchange_for_tguser(telegram_user_id, name)
        if exists is True:
            raise Exception(f"Запись о бирже/кошельке {name} для пользователя с telegram_id = {telegram_user_id} уже существует")

        exists, user_or_error = TelegramUser.find_django_user(telegram_user_id)
        if exists is True:
            exch = UserExchange(user=user_or_error,
                                name=name,
                                api_key=api_key,
                                sec_key=sec_key,
                                passwd=passwd,
                                is_active=is_active,
                                default_portfolio_id=default_portfolio_id,
                                last_sync_time=last_sync)
            exch.save()
            return exch
        else:
            # Пользователь не был найден - возвращаем ошибку вызывающему
            raise Exception(user_or_error)

    @staticmethod
    def delete_exchange_by_tguser(telegram_user_id, name):
        """
        Удаление биржи для пользователя с заданным telegram_id
        :param telegram_user_id: id пользователя в telegram
        :param name: Имя биржи - одно из предопределенных в settings.EXCHANGE_LIST
        :return: result: Boolean or None, error_string: string)
        """
        exists, exch_or_error = UserExchange.find_exchange_for_tguser(telegram_user_id, name)
        if exists is False:
            return False, f"Запись о бирже/кошельке {name} для пользователя с telegram_id = {telegram_user_id} не существует"
        if exists is None:
            return exists, exch_or_error
        try:
            exch_or_error.delete()
            return True, ""
        except Exception as e:
            err = f"Ошибка удаления записи о бирже/кошельке для пользователя с telegram_id = {telegram_user_id}: {e}"
            # logger.error(err)
            return None, err
