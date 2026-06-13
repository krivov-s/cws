from django.db import models
from django.db.models import UniqueConstraint
from django.conf import settings

import logging
logger = logging.getLogger(__name__)
# from crum import get_current_user
# from django.contrib.auth.models import User
# from datetime import datetime


class Coin(models.Model):
    """
    Монета
    """

    # region === Определение полей ===
    ticker = models.CharField(max_length=10, blank=False, verbose_name="Тикер")
    name = models.CharField(max_length=255, blank=False, verbose_name="Полное имя")
    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Монета"
        # indexes = [
        #     models.Index(fields=['ticker']),
        # ]
        constraints = [
            UniqueConstraint(fields=['ticker'], name='Уникальный тикер монеты'),
        ]

    # endregion

    @property
    def short_ticket(self):
        if self.ticker == settings.TICKER_USD:
            return "$"
        else:
            return self.ticker

    @staticmethod
    def check_add_coin(ticker: str, do_save: bool = True):
        """
        Проверка наличия монеты в БД. Если не найдена - создает новую
        """
        logger.debug("Проверка и создание монеты")
        ticker = ticker.upper()
        coin = Coin.objects.filter(ticker=ticker).first()
        if coin is None:
            coin = Coin(ticker=ticker, name=ticker)
            if do_save:
                coin.save()
        return coin

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)
