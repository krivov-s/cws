from django.conf import settings
from decimal import *
from django.db import models
from django.contrib.auth.models import User
from .coin_pair import CoinPair
from .coin import Coin
from .user_portfolio import UserPortfolio
from .user_wallet import UserWallet
from .user_exchange import UserExchange
from core.redis.redis_global import get_quote
# from datetime import datetime, timezone
# from django.db.models import QuerySet
# from datetime import datetime
# from core.redis import redis_global as redis_server
# from crum import get_current_user
# from django.conf import settings
# from .coin import Coin


class Deal(models.Model):
    """
    Запись о сделке. В сделку может входить несколько ордеров.
    Все методы по расчету сделки реализованы в классе Trade.
    """
    # region === Определение полей ===
    coin_pair = models.ForeignKey(to=CoinPair, related_name='deals_coin_pair', on_delete=models.RESTRICT, null=False, verbose_name="Торговая пара")
    """Торговая пара сделки"""

    wallet_coin_base = models.ForeignKey(to=UserWallet, related_name='deals_wallet_base', on_delete=models.RESTRICT, null=False, verbose_name="Кошелек базовой монеты")
    """Кошелек базовой монеты"""

    wallet_coin_quote = models.ForeignKey(to=UserWallet, related_name='deals_wallet_quote', on_delete=models.RESTRICT, null=False, verbose_name="Кошелек котируемой монеты")
    """Кошелек монеты которовки"""

    portfolio = models.ForeignKey(to=UserPortfolio, related_name='deals_portfolios', on_delete=models.RESTRICT, null=False, verbose_name="Портфель")
    """Портфель, в который отнесена сделка"""

    # Пользователь - владелец сделки
    # user = models.ForeignKey(to=User, related_name='deals_users', on_delete=models.RESTRICT, null=False, verbose_name="Пользователь")
    # Биржа пользователя, на которой ведется сделка
    # exchange = models.ForeignKey(to=UserExchange, related_name='deals_exchanges', on_delete=models.RESTRICT, null=True, verbose_name="Биржа пользователя")
    active = models.BooleanField(verbose_name="Сделка активна", default=True)
    """Признак активности сделки"""

    # Параметры сделки (рассчитываются при сохранении ордеров и привязке их к сделке)
    rate_open = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Курс открытия")
    volume_open = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Объем открытия")
    volume_close = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Объем закрытия")

    volume_used = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Объем использования")
    """Объем средств из сделки, который был использован для покупки других монет"""

    volume_withdrawal = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Объем вывода")
    """Объем средств, который был выведен с бирж безвовзратно (на расходы), при нахождении в данной сделке
    Например - купить лайткоин и вывести его для оплаты TradingView"""

    # С комиссиями есть засада: чисто теоретически если сделка открывается/закрывается на разных биржах,
    # комиссии могут браться в разных монетах. Здесь пока комиссии просто суммируются.
    # Монеты, в которых берутся комиссии за покупку и продажу, фиксируются по первой соответствующей комиссии
    comission_open = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Комиссия открытия")
    comission_open_coin = models.ForeignKey(to=Coin, related_name='deals_coin_comission_open', on_delete=models.RESTRICT, null=True, verbose_name="Монета комиссии открытия")
    comission_close = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Комиссия закрытия")
    comission_close_coin = models.ForeignKey(to=Coin, related_name='deals_coin_comission_close', on_delete=models.RESTRICT, null=True, verbose_name="Монета комиссии закрытия")

    pnl = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Общий PnL по сделке")
    """Зафиксированный PnL по сделке. По мере частичного закрытия - накапливается"""

    time_open = models.DateTimeField(auto_now_add=True, verbose_name="Дата открытия")
    time_close = models.DateTimeField(auto_now_add=True, verbose_name="Дата закрытия")

    pnl_levels = models.CharField(max_length=1024, blank=True, null=False, default='', verbose_name="Уровни контроля прибыли (json)")
    """Набор критерев для контроля уровня pnl (json)"""

    comment = models.CharField(max_length=1024, null=True, blank=True, verbose_name="Комментарий")
    """Комментарий к позиции"""

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Сделка"
        indexes = [
            models.Index(fields=['coin_pair_id']),
            models.Index(fields=['portfolio_id']),
        ]
    # endregion

    class CurrentPnl(object):
        """
        Вспомогательный класс для хранения рассчитанных данных по текущей доходности
        """
        def __init__(self, *args, **kwargs):
            self.pnl_val = Decimal()
            self.pnl_prc = Decimal()
            self.quote = Decimal()


    def __str__(self):
        if self.pk is not None:
            s_name = f"Сделка id={self.pk} "
        else:
            s_name = "Новая сделка "
        if self.coin_pair is not None and self.portfolio is not None:
            s_name += f"{self.coin_pair.symbol} at {self.portfolio.name}:{self.portfolio.user.username}"
        return s_name

    # def __init__(self, *args, **kwargs):
    #     super().__init__(self, *args, **kwargs)
    #     self.init_calc_attrs()

    # @classmethod
    # def create(cls, **kwargs):
    #     deal = cls(kwargs)
    #     deal.init_calc_attrs()
    #     return deal

    def init_calc_attrs(self):
        self.active = False
        self.rate_open = Decimal(0)
        self.volume_open = Decimal(0)
        self.volume_close = Decimal(0)
        self.volume_used = Decimal(0)
        self.volume_withdrawal = Decimal(0)
        self.comission_open = Decimal(0)
        self.comission_close = Decimal(0)
        self.pnl = Decimal(0)
        self.time_open = None
        self.time_close = None

    @property
    def volume(self) -> Decimal:
        """
        Вычислимый атрибут - объем позиции. Комиссии уже были учтены в расчете объема открытия и закрытия позиции,
        поэтому просто возвращаем разницу между объемом покупки и объемом продажи с учетом возможно
        состоявшегося уже вывода средств (volume_withdrawal) или их использования для покупки других монет (volume_used)
        :return: Фактический текущий объем в монете сделки (монеты в наличии, не выведенные и не использованные)
        """
        if self.volume_open is None:
            self.volume_open = Decimal(0)
        if self.volume_close is None:
            self.volume_close = Decimal(0)
        if self.volume_used is None:
            self.volume_used = Decimal(0)
        if self.volume_withdrawal is None:
            self.volume_withdrawal = Decimal(0)
        # if self.comission_open is None:
        #     self.comission_open = 0
        return Decimal(self.volume_open - self.volume_close - self.volume_withdrawal - self.volume_used)

    @property
    def sum_current(self) -> Decimal:
        """
        Получает значение текущего курса из redis_server и возвращает текущую стоимость позиции в котируемой валюте
        Например, для позиции BTC/USDT возвращает стоимость позиции в USDT
        :return: текущая стоимость позиции
        """
        sum_p: Decimal = Decimal(0)
        if self.coin_pair is not None:
            quote = get_quote(f"{self.coin_pair.coin_base.ticker}{self.coin_pair.coin_quote.ticker}")
            sum_p = Decimal(round(self.volume * quote, settings.DIGITS_IN_COINS))
        return sum_p

    @property
    def pnl_current(self) -> CurrentPnl:
        """
        Получает значение текущего курса из redis_server и возвращает новый объект типа CurrentPnl
        с рассчитанными на основании только что полученного курса значениями pnl
        :return: текущий pnl
        """
        pnl = self.CurrentPnl()
        if self.coin_pair is not None:
            pnl.quote = get_quote(f"{self.coin_pair.coin_base.ticker}{self.coin_pair.coin_quote.ticker}")
            if self.volume > 0 and self.rate_open > 0:
                pnl.pnl_val = self.volume * (pnl.quote - self.rate_open)
                pnl.pnl_prc = (pnl.quote - self.rate_open) * 100 / self.rate_open
        return pnl

    def get_symbol(deal_id: int) -> str:
        deal = Deal.objects.select_related('coin_pair', 'coin_pair__coin_base', 'coin_pair__coin_quote').get(id=deal_id)
        return deal.coin_pair.symbol

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)

    # def query_deals(user_id: int, coin: str = "", is_active: bool = True) -> QuerySet:
    #     queryset = Deal.objects.filter(exchange__user_id=user_id)
    #     if len(coin) > 0:
    #         queryset = queryset.filter(coin_pair__coin_base__ticker=coin, active=is_active)
    #     return queryset
