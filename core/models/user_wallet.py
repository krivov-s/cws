from datetime import datetime
from django.db import models
from django.db.models import UniqueConstraint
from crum import get_current_user
from .coin import Coin
from .user_exchange import UserExchange
from django.contrib.auth.models import User
from decimal import *

import logging
logger = logging.getLogger(__name__)

class UserWallet(models.Model):
    """
    Кошелек пользователя
    """
    # region === Определение полей ===
    user = models.ForeignKey(to=User, related_name='user_wallets_user', on_delete=models.RESTRICT, null=False, verbose_name="Пользователь")
    coin = models.ForeignKey(to=Coin, related_name='user_wallets_coin', on_delete=models.RESTRICT, null=False, verbose_name="Монета")

    # balance = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Баланс")
    # """Актуальный фактический депозит на кошельке. Уменьшается при любой трате, увеличивается при любом пополнении."""

    amount_depo = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Депозит")
    """Средства, депонированные в кошелек переводом"""
    amount_trades = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Открытые позиции")
    """Средства, поступившие в кошелек по результатам открытия сделок (открытые позиции)"""
    amount_used = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Использовано для открытия позиций")
    """Перепроданные средства из числа поступивших в кошелек по результатам открытия сделок (открытые позиции), т.е.
    на эти средства были куплены другие монеты"""
    # balance_total = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Общий баланс")
    # balance_busy = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Баланс в сделках")
    comment = models.CharField(max_length=64, verbose_name="Примечание")

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    @property
    def balance(self):
        """Баланс кошелька"""
        return self.amount_depo + self.amount_trades - self.amount_used

    @property
    def amount_trades_free(self):
        """Остаток средств, полученных от покупки, которые еще не были перепроданы"""
        return self.amount_trades - self.amount_used

    class Meta:
        verbose_name = "Общий кошелек"

        constraints = [
            UniqueConstraint(fields=['user', 'coin'], name='Уникальный кошелек по монете для пользователя'),
        ]

    # endregion

    def __str__(self):
        if self.pk is not None:
            s_name = f"Кошелек "
        else:
            s_name = "Новый кошелек "

        if self.coin is not None:
            s_name += f"{self.coin.ticker}"

        if self.user is not None:
            s_name += f" {self.user.username}"

        return s_name

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)

    @staticmethod
    def create_new(user: User, coin: Coin, comment = ""):
        wallet = UserWallet()
        wallet.comment = comment
        wallet.user = user
        wallet.coin = coin
        wallet.amount_depo = Decimal(0)
        wallet.amount_trades = Decimal(0)
        wallet.amount_used = Decimal(0)
        # wallet.balance_total = Decimal(0)
        # wallet.balance_busy = Decimal(0)
        wallet.save()
        # wallet.refresh_from_db()
        return wallet

    @staticmethod
    def check_create_wallet(user: User, coin_ticket: str, comment ="", save_objects: bool = True):
        logger.debug("Проверка и создание кошелька")
        wallet = UserWallet.objects.select_related('coin').filter(coin__ticker=coin_ticket, user=user).first()
        if wallet is None:
            wallet = UserWallet()
            wallet.coin = Coin.check_add_coin(coin_ticket, save_objects)
            wallet.user = user
            wallet.amount_depo = Decimal(0)
            wallet.amount_trades = Decimal(0)
            wallet.amount_used = Decimal(0)
            # wallet.balance_total = Decimal(0)
            # wallet.balance_busy = Decimal(0)
        return wallet
