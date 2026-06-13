import datetime
from decimal import Decimal
from django.db import models
# from django.db.models import UniqueConstraint
# from django.conf import settings
from core.models import CoinPair, UserExchange, Coin
from core.common.classes import OrderDir, OrderType, OrderTPSL
from trading.experts.exchange_order import ExchangeOrder

import logging
logger = logging.getLogger(__name__)


class PositionType:
    LONG = 'long'
    LONG_VERB = 'Длинная позиция'
    SHORT = 'short'
    SHORT_VERB = 'Короткая позиция'
    ARRAY = [LONG, SHORT]
    CHOICES = [
        (LONG, LONG_VERB),
        (SHORT, SHORT_VERB)
    ]


class Position(models.Model):
    """
    Позиция для робота-эксперта
    TODO: нужно увязать это все с существующими объектами core.models.Deal и core.models.Trade. Position - времянка.
    """
    # region ========== Определение полей объекта БД ==========
    exchange = models.ForeignKey(to=UserExchange, on_delete=models.RESTRICT, null=False, verbose_name="Биржа")
    """Биржа, на котором держится позиция"""
    coin_pair = models.ForeignKey(to=CoinPair, related_name='position_coin_pair', on_delete=models.RESTRICT, null=False, verbose_name="Торговая пара")
    """Торговая пара"""
    volume = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Кол-во монет")
    """Кол-во монет (объем) сделки"""
    position_type = models.CharField(max_length=64, choices=PositionType.CHOICES, verbose_name="Тип позиции")
    """Тип позиции long/short"""
    exchange_position_id = models.CharField(max_length=128, blank=True, null=True, verbose_name="ID позиции на бирже")
    """Идентификатор позиции на бирже для ее управления через API"""

    open_time = models.DateTimeField(verbose_name="Дата открытия позиции")
    open_rate = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Курс открытия")
    open_fee_value = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Сумма комиссии за открытие")
    open_fee_coin = models.ForeignKey(to=Coin, related_name='position_coin_fee_open', on_delete=models.RESTRICT, blank=True, null=True, verbose_name="Монета комиссии за открытие")
    open_trades = models.CharField(max_length=255, blank=True, null=True, verbose_name="Трейды на открытие")
    """json с id трейдов на бирже, которыми открывалась данная позиция"""

    close_time = models.DateTimeField(verbose_name="Дата закрытия позиции")
    close_rate = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Курс закрытия")
    close_fee_value = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="Сумма комиссии за закрытия")
    close_fee_coin = models.ForeignKey(to=Coin, related_name='position_coin_fee_close', on_delete=models.RESTRICT, blank=True, null=True, verbose_name="Монета комиссии за закрытия")
    close_trades = models.CharField(max_length=255, blank=True, null=True, verbose_name="Трейды на закрытие")
    """json с id трейдов на бирже, которыми закрывалась данная позиция"""

    pnl = models.DecimalField(max_digits=24, decimal_places=9, verbose_name="PnL")
    source = models.CharField(max_length=64, blank=True, null=True, verbose_name="Источник")
    """Откуда в базу пришла сделка (загрузка данных/биржа/ручной ввод/робот и др.)"""

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")
    # endregion

    class Meta:
        verbose_name = "Позиция"
        # indexes = [
        #     models.Index(fields=['ticker']),
        # ]
        # constraints = [
        #     UniqueConstraint(fields=['ticker'], name='Уникальный тикер монеты'),
        # ]
    # endregion

    def __init__(self, *args, **kwargs):
        super(Position, self).__init__(*args, **kwargs)
        self.exchange = None
        self.coin_pair = None
        self.volume = Decimal('0')
        self.position_type = ""
        self.exchange_position_id = 0

        self.open_time = datetime.datetime.min
        self.open_rate = Decimal(0)
        self.open_fee_value = Decimal(0)
        self.open_fee_coin = None
        self.open_trades = ""

        self.close_time = datetime.datetime.min
        self.close_rate = Decimal(0)
        self.close_fee_value = Decimal(0)
        self.close_fee_coin = None
        self.close_trades = ""

        self.pnl = Decimal(0)
        self.source = ""

        self.orders_open = []
        """Массив с ордерами :py:class:`~trading.experts.exchange_order.ExchangeOrder`, 
        которые должны быть выполнены на бирже для **открытия позиции**"""

        self.orders_sl = []
        """Массив с ордерами :py:class:`~trading.experts.exchange_order.ExchangeOrder`, 
        которые должны быть выполнены на бирже - **Stop loss**"""

        self.orders_tp = []
        """Массив с ордерами :py:class:`~trading.experts.exchange_order.ExchangeOrder`, 
        которые должны быть выполнены на бирже - **Take profit**"""

    @property
    def orders_open_count(self):
        return len(self.orders_open)
        # if self.__orders_count == -1:
        #     return len(self.orders_open)
        # else:
        #     # Эта ветка должна работать только в режиме симуляции
        #     return self.__orders_count

    # @orders_count.setter
    # def orders_count(self, val: int):
    #     self.__orders_count = val

    def is_empty(self):
        return self.volume == Decimal('0')

    def calc_pnl(self, rate: Decimal = Decimal(0)):
        rate = self.close_rate if rate == Decimal(0) else rate
        if self.position_type == PositionType.LONG:
            self.pnl = self.volume * (rate - self.open_rate)
        else:
            self.pnl = self.volume * (self.open_rate - rate)

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)

    def add_exchange_order(self, order: ExchangeOrder) -> None:
        """
        Метод фиксирует в позиции ордер, который был фактически **исполнен** на бирже!
        :param order: Ордер, который исполнился на бирже.
        :type order: ExchangeOrder
        :return: None
        """
        if self.volume == 0:
            self.open_time = datetime.datetime.now()

        # Если позиция еще пустая - ее тип определяется автоматически по направлению ордера
        if self.is_empty():
            self.position_type = PositionType.LONG if order.direction == OrderDir.BUY else PositionType.SHORT

        if self.position_type == PositionType.LONG:
            if order.direction == OrderDir.BUY:
                trade_type = OrderType.OPEN
            else:
                trade_type = OrderType.CLOSE
        else:
            if order.direction == OrderDir.SELL:
                trade_type = OrderType.OPEN
            else:
                trade_type = OrderType.CLOSE

        # В зависимости от trade_type работа ведется с одним из массивов ордеров: orders_open, orders_tp или orders_sl
        if trade_type == OrderType.OPEN:
            self.open_rate = (self.open_rate * self.volume + order.volume * order.rate) / (self.volume + order.volume)
            self.volume += order.volume
            self.open_fee_value += order.fee_value
            self.open_trades += ";" + order.order_id
            # Если значение orders_count != -1 - значит включен режим ручного подсчета кол-ва ордеров
            if self.orders_open_count != -1:
                self.orders_open_count += 1
        else:
            if order.direction == OrderDir.SELL:
                self.pnl += order.volume * (order.rate - self.open_rate)
            else:
                self.pnl += order.volume * (self.open_rate - order.rate)

            self.volume -= trade.volume
            self.close_fee_value += trade.fee_value
            self.close_time = trade.trade_time
            self.close_trades += ";" + trade.trade_id

        # TODO: PnL уменьшаем на сумму комиссии, считаем пока что она в USDT
        self.pnl -= trade.fee_value

