from datetime import datetime
# from decimal import *


class OrderDir:
    BUY = 'buy'
    BUY_VERB = 'Покупка'
    SELL = 'sell'
    SELL_VERB = 'Продажа'
    ARRAY = [BUY, SELL]
    CHOICES = [
        (BUY, BUY_VERB),
        (SELL, SELL_VERB)
    ]


class OrderType:
    OPEN = 'open'
    OPEN_VERB = 'Открытие'
    CLOSE = 'close'
    CLOSE_VERB = 'Закрытие'
    ARRAY = [OPEN, CLOSE]
    CHOICES = [
        (OPEN, OPEN_VERB),
        (CLOSE, CLOSE_VERB)
    ]


class OrderTPSL:
    TP = 'tp'
    TP_VERB = 'Take profit'
    SL = 'sl'
    SL_VERB = 'Stop loss'
    ARRAY = [TP, SL]
    CHOICES = [
        (TP, TP_VERB),
        (SL, SL_VERB)
    ]


# Класс с атрибутами ордера
class OrderParams(object):
    def __int__(self):
        self.trade_id = 0
        self.trade_time = datetime.now()
        self.exchange_id = 0
        self.symbolpair = "BTCUSDT"
        self.amount = 0.0
        self.direction = "buy/sell"
        self.type = "open/close"
        self.price = 0.0
        self.fee_value = 0.0
        self.fee_coin = "BTC"
        self.order_num = 123456


class DealParams(object):
    def __int__(self):
        self.deal_id = 0
        self.deal_volume = 0.0
        self.deal_volume_open = 0.0
        self.deal_volume_close = 0.0
        self.deal_comission_open = 0.0
        self.deal_comission_close = 0.0
        self.time_open = datetime.now()
        self.time_close = datetime.now()
        self.rate_open = 0.0
        self.PnL = 0.0
        self.current_rate = 0.0  # текущая цена монеты
        self.current_pnl = (self.current_rate - self.rate_open) * self.deal_volume
        self.exchange_id = 0
