from datetime import datetime, timezone
from decimal import *
from django.db import models
from django.db.models import UniqueConstraint, QuerySet
from .coin import Coin
from .deal import Deal
from .user_exchange import UserExchange
from core.common.classes import OrderDir, OrderType

# import core.models
# from crum import get_current_user
# from django.db import transaction
# from django.contrib.auth.models import User
# from django.conf import settings
# from datetime import datetime
# from .coin_pair import CoinPair
# from decimal import *
# from core.redis import get_token_quote


class Trade(models.Model):
    """
    Запись о биржевом ордере
    """
    # region === Константы класса ===
    ORDER_DIR_BUY = OrderDir.BUY
    ORDER_DIR_SELL = OrderDir.SELL
    # ORDER_DIR_BUY_VERBOSE = OrderDir.BUY_VERB
    # ORDER_DIR_SELL_VERBOSE = OrderDir.SELL_VERB
    # ORDER_DIRS = [ORDER_DIR_BUY, ORDER_DIR_SELL]
    # ORDER_DIR_CHOICES = [
    #     (ORDER_DIR_BUY, ORDER_DIR_BUY_VERBOSE),
    #     (ORDER_DIR_SELL, ORDER_DIR_SELL_VERBOSE)
    # ]
    ORDER_TYPE_OPEN = OrderType.OPEN
    ORDER_TYPE_CLOSE = OrderType.CLOSE
    # ORDER_TYPES = [ORDER_TYPE_OPEN, ORDER_TYPE_CLOSE]
    # ORDER_TYPE_CHOICES = [
    #     (ORDER_TYPE_OPEN, OrderType.OPEN_VERB),
    #     (ORDER_TYPE_CLOSE, OrderType.CLOSE_VERB)
    # ]

    # class Sources:
    #     CCXT = 'ccxt'
    #     PYBIT = 'pybit'
    #     DATA_LOADER = 'data_loader'
    #     MANUAL = 'manual'

    # endregion

    # region === Определение полей ===

    # Биржа, на которой зарегистрирован данный ордер
    exchange = models.ForeignKey(to=UserExchange, on_delete=models.RESTRICT, null=False, verbose_name="Биржа")
    # Сделка, к которой относится данный ордер
    deal = models.ForeignKey(to=Deal, on_delete=models.RESTRICT, null=False, verbose_name="Сделка")
    # Идентификатор трейда с биржи
    trade_id = models.CharField(max_length=64, blank=False, verbose_name="Id транзации/трейда на бирже")
    # Дата/время исполнения ордера на бирже
    trade_time = models.DateTimeField(blank=False, verbose_name="Время ордера")
    # Торговая пара ордера - однозначно определяется сделкой
    # coin_pair = models.ForeignKey(to=CoinPair, related_name='trades_coin_pair', on_delete=models.RESTRICT, null=False, verbose_name="Торговая пара (инструмент,символ)")
    # Кол-во монет (объем) сделки
    volume = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Кол-во монет")
    # Направление сделки (buy, sell)
    trade_dir = models.CharField(max_length=64, choices=OrderDir.CHOICES, verbose_name="Направление трейда")
    # Тип сделки (открытие, закрытие)
    trade_type = models.CharField(max_length=64, choices=OrderType.CHOICES, verbose_name="Тип трейда")
    # Курс сделки
    rate = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Курс")
    # Сумма комиссии за операцию
    fee_value = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Сумма комиссии")
    # Монета, в которой берется комиссия за операцию
    fee_coin = models.ForeignKey(to=Coin, related_name='trades_coin_fee', on_delete=models.RESTRICT, blank=True, null=True, verbose_name="Монета комиссии")
    # Сумма прибыли/убытка по закрытию сделки (в монете coin_quote)
    pnl = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="PnL")
    # Откуда в базу пришла сделка (загрузка данных/биржа/ручной ввод и др.)
    source = models.CharField(max_length=64, blank=True, null=True, verbose_name="Источник")

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Биржевой ордер"
        constraints = [
            # UniqueConstraint(fields=['trade_id', 'exchange_id'], name='Уникальный трейд'),
        ]
        # unique_together = (('trade_id', 'exchange'), )
        indexes = [
            # models.Index(fields=['trade_id', 'exchange']),
            models.Index(fields=['trade_time']),
            models.Index(fields=['deal_id']),
        ]

    # endregion

    def __str__(self):
        if self.pk is not None:
            s_name = f"Трейд "
        else:
            s_name = "Новый трейд "
        try:
            s_name += f"{self.deal.coin_pair.symbol}"
            s_name += f" at {self.exchange.name}:{self.exchange.user.username}"
            s_name += f" {self.trade_dir} {self.volume}"
        except Exception:
            pass
        return s_name

    def init_attrs(self):
        self.exchange = None
        self.deal = None
        self.trade_id = ""
        self.trade_time = datetime.min.replace(tzinfo=timezone.utc)
        self.volume = Decimal(0)
        self.trade_dir = ""
        self.trade_type = ""
        self.rate = Decimal(0)
        self.fee_value = Decimal(0)
        self.fee_coin = None
        self.pnl = Decimal(0)
        self.source = ""

    @staticmethod
    def find_trade_by_trade_id(tr_id, exch: UserExchange):
        try:
            return Trade.objects.get(trade_id=tr_id, exchange=exch)
        except Trade.DoesNotExist:
            return None

    def save(self, *args, **kwargs):
        """
        Переопределенный метод сохранения ордера, выполняются все неободимые проверки и инициализации
        ВНИМАНИЕ! МЕТОД НЕ БУДЕТ ВЫЗВАН ПРИ МАССОВЫХ ОПЕРАЦИЯХ (QuerySet.update)
        """
        try:
            self.__on_before_save()
        except AttributeError:
            pass
        super().save(*args, **kwargs)

    def delete(self, using=None, keep_parents=False):
        """
        Переопределенный метод удаления ордера, проверяется возможность удаления
        ВНИМАНИЕ! МЕТОД НЕ БУДЕТ ВЫЗВАН ПРИ МАССОВЫХ ОПЕРАЦИЯХ (QuerySet.delete), ПРИ КАСКАДНОМ УДАЛЕНИИ
        """
        super().delete(using, keep_parents)

    def __on_before_save(self):
        """
        В методе выполняются все неободимые проверки, преобразования, догрузка атрибутов
        """
        # if self._state.adding
        # region ==== Проверка обязательных атрибутов ===
        if self.exchange is None:
            raise Exception("Не установлена биржа, на которой зарегистрирована сделка")
        if self.trade_id is None or len(self.trade_id) == 0:
            raise Exception("Не установлена идентификатор трейда с биржи")
        if self.trade_time is None:
            raise Exception("Не установлено время регистрации трейда на бирже")
        # if self.coin_pair is None:
        #     raise Exception("Не установлена торговая пара трейда")
        if self.deal is None:
            raise Exception("Не установлена сделка, к которой привязывается трейд")
        if self.volume is None or self.volume <= 0:
            raise Exception("Не установлен объем трейда")
        if self.trade_dir is None or self.trade_dir not in OrderDir.ARRAY:
            raise Exception("Некорректно установлено направление трейда (покупка/продажа)")
        if self.trade_type is None or self.trade_type not in OrderType.ARRAY:
            raise Exception("Некорректно установлен тип трейда (открытие/закрытие позиции)")
        if self.rate is None or self.rate <= 0:
            raise Exception("Не установлен курс трейда")
        # endregion

    @staticmethod
    def query_trades(user_id: int, portfolio_id: str = "", coin_id: str = "", date_1: datetime = datetime.min, date_2: datetime = datetime.min) -> QuerySet:
        """
        Получение списка трейдов в соответствии с заданными параметрами
        :param user_id: идентификатор пользователя django
        :param portfolio_id: id портфеля, если задан - выборка ограничивается заданным портфелем
        :param coin_id: id монеты, если * - все монеты пользователя
        :param date_1: дата начала периода, если datetime.min - не учитывается (берется с самого начала)
        :param date_2: дата окончания периода, если datetime.min - не учитывается (берется до самого конца)
        :return: QuerySet
        """
        queryset = Trade.objects.select_related('deal__coin_pair',
                                                'deal__coin_pair__coin_base',
                                                'deal__coin_pair__coin_quote')
        if len(portfolio_id) > 0:
            queryset = queryset.filter(deal__portfolio_id=portfolio_id)
        if len(coin_id) > 0 and coin_id != "*":
            queryset = queryset.filter(deal__coin_pair__coin_base_id=coin_id)
        if date_1 is not None and date_1 != datetime.min:
            queryset = queryset.filter(trade_time__gte=date_1)
        if date_2 is not None and date_2 != datetime.min:
            queryset = queryset.filter(trade_time__lte=date_2)
        queryset = queryset.filter(exchange__user_id=user_id)
        return queryset

    # def set_coins_from_tickers(self, pair: str, coin_fee_ticker: str):
    #     """
    #     Вспомогательный метод. Разбивиает пару на отдельные тикеры, читает из БД монету по комиссии (при наличии)
    #     При отсутствии монеты - создает ее, автором объекта указывается пользователь из аргумента user
    #     """
    #     self.coin_pair = CoinPair.find_by_pair(pair)
    #     if hasattr(self, 'coin_pair') is False or self.coin_pair is None:
    #         self.coin_pair = CoinPair()
    #         self.coin_pair.set_coins(pair)
    #     if len(coin_fee_ticker) > 0:
    #         coin_fee_ticker = coin_fee_ticker.upper()
    #         if coin_fee_ticker == self.coin_pair.coin_base.ticker:
    #             self.fee_coin = self.coin_pair.coin_base
    #         elif coin_fee_ticker == self.coin_pair.coin_quote.ticker:
    #             self.fee_coin = self.coin_pair.coin_quote
    #         else:
    #             self.fee_coin = Coin.check_add_coin(coin_fee_ticker)
    #     else:
    #         self.fee_coin = None
    #
