import json
from decimal import *
from core.models import Trade
from django.conf import settings
from datetime import datetime
# from core.redis import redis_global as redis_server


class RMessagePriceChange(object):
    """
    Экземпляры этого класса используются при передаче сообщений об изменении цен между подсистемами
    """
    def __init__(self):
        self.user_id = 0
        self.tg_chat_id = 0
        self.deal_id = 0
        self.symbol = ""
        self.pnl_prc = Decimal(0)
        self.pnl_val = Decimal(0)
        self.rate = Decimal(0)
        self.is_increasing = True
        self.is_zero_cross = False
        # self.info_message = ""

    def __str__(self):
        return f"Price change user_id={self.user_id} {self.symbol} {self.pnl_prc}% "

    def get_dct(self) -> {}:
        return {
            'user_id': str(self.user_id),
            'tg_chat_id': str(self.tg_chat_id),
            'deal_id': str(self.deal_id),
            'symbol': self.symbol,
            'pnl_prc': str(self.pnl_prc),
            'pnl_val': str(self.pnl_val),
            'rate': str(self.rate),
            'is_increasing': str(self.is_increasing),
            'is_zero_cross': str(self.is_zero_cross)
            # 'info_message': str(self.info_message)
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.user_id = int(json_obj['user_id'])
        self.tg_chat_id = json_obj['tg_chat_id']
        self.deal_id = json_obj['deal_id']
        self.symbol = json_obj['symbol']
        self.pnl_prc = Decimal(json_obj['pnl_prc'])
        self.pnl_val = Decimal(json_obj['pnl_val'])
        self.rate = Decimal(json_obj['rate'])
        self.is_increasing = True if json_obj['is_increasing'].lower() in ['true', '1', 'yes'] else False
        self.is_zero_cross = True if json_obj['is_zero_cross'].lower() in ['true', '1', 'yes'] else False
        # self.info_message = json_obj['info_message']

    @property
    def info_message(self) -> str:
        sdir = "UP" if self.is_increasing is True else "DOWN"
        return f"<b>{self.symbol}: {sdir}</b> {round(self.pnl_prc, settings.DIGITS_IN_PRC):+n}%"


class RMessageTrade:
    """
    Экземпляры этого класса используются при передаче сообщений о сделках между подсистемами
    """
    def __init__(self):
        self.user_name = ""
        self.exchange_name = ""
        self.symbol = ""
        self.volume = Decimal(0)
        self.trade_dir = "Покупка/Продажа"
        self.trade_time = datetime.min
        self.rate = Decimal(0)
        self.pnl = Decimal(0)
        # self.info_message = ""

    def __str__(self):
        return f"{self.user_name}.{self.exchange_name} {self.trade_dir} {self.symbol} {self.volume} по цене {self.rate}"

    def get_dct(self) -> {}:
        return {
            'user_name': self.user_name,
            'exchange_name': self.exchange_name,
            'symbol': self.symbol,
            'volume': str(self.volume),
            'trade_dir': self.trade_dir,
            'rate': str(self.rate),
            'pnl': str(self.pnl),
            'trade_time': self.trade_time.strftime("%Y-%m-%d %H:%M:%S.%f%z"),
            'info_message': str(self.info_message)
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_trade(self, trade: Trade) -> None:
        if trade is None:
            raise Exception(f"Передан Trade=None")
        if trade.exchange is None:
            raise Exception(f"У переданного Trade не установлен атриубт exchange")
        if trade.deal is None:
            raise Exception(f"У переданного Trade не установлен атриубт deal")
        self.user_name = trade.exchange.user.username
        self.exchange_name = trade.exchange.name
        self.symbol = trade.deal.coin_pair.symbol
        self.volume = round(trade.volume, settings.DIGITS_IN_COINS)
        self.trade_dir = trade.trade_dir
        self.trade_time = trade.trade_time
        self.rate = round(trade.rate, settings.DIGITS_IN_COINS)
        self.pnl = round(trade.pnl, settings.DIGITS_IN_COINS)
        # self.info_message = f"Зарегистрирована новая сделка:\n{trade.exchange.name}\n{trade.trade_time}\n{trade.deal.coin_pair.symbol}\n{trade.trade_dir}\n{trade.volume}\nprice={trade.rate}"

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.user_name = json_obj['user_name']
        self.exchange_name = json_obj['exchange_name']
        self.symbol = json_obj['symbol']
        self.volume = Decimal(json_obj['volume'])
        self.trade_dir = json_obj['trade_dir']
        self.rate = Decimal(json_obj['rate'])
        self.trade_time = datetime.strptime(json_obj['trade_time'], "%Y-%m-%d %H:%M:%S.%f%z")
        self.pnl = Decimal(json_obj['pnl'])
        # self.info_message = json_obj['info_message']

    @property
    def info_message(self) -> str:
        dt = self.trade_time.strftime('%Y-%m-%d %H:%M:%S')
        msg = f"<b>Новая сделка:</b>\n" \
               f"{self.exchange_name}\n" \
               f"{dt}\n" \
               f"{self.symbol}\n" \
               f"{self.trade_dir}\n" \
               f"volume={round(self.volume, settings.DIGITS_IN_COINS):n}\n" \
               f"price={round(self.rate, settings.DIGITS_IN_COINS):n}\n" \
               f"sum={round(self.volume*self.rate, settings.DIGITS_IN_COINS):n}"
        if self.pnl != 0:
            if settings.TICKER_USD in self.symbol:
                msg += f"\npnl={round(self.pnl, settings.DIGITS_IN_USD):n}$"
            else:
                msg += f"\npnl={round(self.pnl, settings.DIGITS_IN_COINS):n}"
        return msg


class RMessageQueryPosition(object):
    """
    Экземпляры этого класса используются при передаче запроса об открытой позиции
    """
    ACTION_QUERY = "query"
    ACTION_DELETE = "delete"
    def __init__(self):
        self.tg_user_id = ""
        self.tg_chat_id = ""
        self.symbol = ""
        self.action = ""

    def __str__(self):
        return f"Запрос по позиции символ={self.symbol} tg_user_id={self.tg_user_id} action={self.action}"

    def get_dct(self) -> {}:
        return {
            'tg_user_id': self.tg_user_id,
            'tg_chat_id': self.tg_chat_id,
            'symbol': self.symbol,
            'action': self.action,
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.tg_user_id = json_obj['tg_user_id']
        self.tg_chat_id = json_obj['tg_chat_id']
        self.symbol = json_obj['symbol']
        self.action = json_obj['action']


class RMessageQueryPNL(object):
    """
    Экземпляры этого класса используются при передаче запроса о прибылях/убытках
    """
    def __init__(self):
        self.tg_user_id = ""
        self.tg_chat_id = ""
        self.interval = ""
        self.date_1 = ""
        self.date_2 = ""
        self.coin_id = ""
        self.portfolio_id = ""


    def __str__(self):
        return f"Запрос PNL tg_user_id={self.tg_user_id}"

    def get_dct(self) -> {}:
        return {
            'tg_user_id': self.tg_user_id,
            'tg_chat_id': self.tg_chat_id,
            'interval': self.interval,
            'date_1': self.date_1,
            'date_2': self.date_2,
            'coin_id': self.coin_id,
            'portfolio_id': self.portfolio_id
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.tg_user_id = json_obj['tg_user_id']
        self.tg_chat_id = json_obj['tg_chat_id']
        self.interval = json_obj['interval']
        self.date_1 = json_obj['date_1']
        self.date_2 = json_obj['date_2']
        self.coin_id = json_obj['coin_id']
        self.portfolio_id = json_obj['portfolio_id']


class RMessageQueryReport(object):
    """
    Экземпляры этого класса используются при передаче запроса о прибылях/убытках
    """
    def __init__(self):
        self.tg_user_id = ""
        self.tg_chat_id = ""
        self.report_name = ""
        self.interval = ""
        self.date_1 = ""
        self.date_2 = ""
        self.coin = ""

    def __str__(self):
        return f"Запрос на отчет {self.report_name} tg_user_id={self.tg_user_id}"

    def get_dct(self) -> {}:
        return {
            'tg_user_id': self.tg_user_id,
            'tg_chat_id': self.tg_chat_id,
            'report_name': self.report_name,
            'interval': self.interval,
            'date_1': self.date_1,
            'date_2': self.date_2,
            'coin': self.coin
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.tg_user_id = json_obj['tg_user_id']
        self.tg_chat_id = json_obj['tg_chat_id']
        self.report_name = json_obj['report_name']
        self.interval = json_obj['interval']
        self.date_1 = json_obj['date_1']
        self.date_2 = json_obj['date_2']
        self.coin = json_obj['coin']
