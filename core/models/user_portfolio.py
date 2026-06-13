from django.db import models
from django.contrib.auth.models import User
from django.db.models.query import QuerySet
from django.db.models import UniqueConstraint
from tgbot.models import TelegramUser
# from datetime import datetime
# from crum import get_current_user
# from .coin import Coin
# from .user_exchange import UserExchange


class UserPortfolio(models.Model):
    """
    Портфель пользователя
    """
    # region === Определение полей ===
    name = models.CharField(max_length=64, verbose_name="Название")
    user = models.ForeignKey(to=User,
                             related_name='user_portfolios_user',
                             on_delete=models.CASCADE,
                             null=False,
                             verbose_name="Пользователь")

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Портфель"
        constraints = [
            UniqueConstraint(fields=['user_id', 'name'], name='Уникальная запись портфеля пользователя'),
        ]

    # endregion
    def __str__(self):
        if self.pk is not None:
            s_name = f"Портфель пользователя id={self.pk} "
        else:
            s_name = "Новый портфель пользователя "
        if len(self.name) > 0:
            s_name += self.name + " "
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
    def get_portfolios_for_tguser(telegram_user_id: int) -> QuerySet:
        """
        Возвращает список записей о портфелях для Telegram - пользователя по его id в телеграм
        :param telegram_user_id: идентификатор пользователя в telegram
        :return: query
        """
        qry1 = TelegramUser.objects.filter(telegram_id=telegram_user_id).values_list("user_id")
        return UserPortfolio.objects.filter(user__in=qry1)

