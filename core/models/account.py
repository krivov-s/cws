from django.db import models
from crum import get_current_user
from .coin import Coin
from .user_exchange import UserExchange
from .user_wallet import UserWallet
from django.contrib.auth.models import User
# from datetime import datetime


class Account(models.Model):
    """
    Счет на бирже
    """

    # region === Константы класса ===
    ACCOUNT_TYPE_MARGIN = 'margin'
    ACCOUNT_TYPE_SPOT = 'spot'
    ACCOUNT_TYPE_WALLET = 'wallet'
    ACCOUNT_TYPES = [ACCOUNT_TYPE_MARGIN, ACCOUNT_TYPE_SPOT, ACCOUNT_TYPE_WALLET]
    ACCOUNT_TYPE_CHOICES = [
        (ACCOUNT_TYPE_MARGIN, 'Маржинальный'),
        (ACCOUNT_TYPE_SPOT, 'Спотовый'),
        (ACCOUNT_TYPE_WALLET, 'Кошелек'),
    ]
    # endregion

    # region === Определение полей ===
    account_type = models.CharField(max_length=64, choices=ACCOUNT_TYPE_CHOICES, verbose_name="Тип счета")
    coin = models.ForeignKey(to=Coin, on_delete=models.RESTRICT, null=False, verbose_name="Монета")
    # Привязка счета к пользователю осуществляется через биржу, поскольку UserExchange - биржа пользователя
    exchange = models.ForeignKey(to=UserExchange, on_delete=models.RESTRICT, null=False, verbose_name="Биржа")
    wallet = models.ForeignKey(to=UserWallet, on_delete=models.RESTRICT, null=False, verbose_name="Кошелек")

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Счет"

    # endregion

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)
