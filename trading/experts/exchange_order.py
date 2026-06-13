from decimal import Decimal
import json
from core.common.classes import OrderDir, OrderType, OrderTPSL


class ExchangeOrder:
    """
    Ордер, отправляемый на биржу или получаемый с биржи. Используется для учета трейдов, в классе :py:class:`~trading.models.position.Position`
    """
    def __init__(self, direction: str = "",
                 order_type: str = "",
                 order_tpsl: str = "",
                 volume: Decimal = Decimal('0'),
                 rate: Decimal = Decimal('0'),
                 order_id: str = "",
                 fee_value: Decimal = Decimal('0')
                 ):
        """
        Создание нового ордера.
        :param direction: направление buy/sell (:py:class:`~core.common.classes.OrderDir`)
        :param order_type: тип ордера open/close (:py:class:`~core.common.classes.OrderType`)
        :param order_tpsl: признак TP или SL (:py:class:`~core.common.classes.OrderTPSL`)
        :param volume: объем ордера (кол-во монет)
        :param rate: цена исполнения
        :param order_id: идентификатор ордера на бирже
        :param fee_value: сумма комиссии
        """
        if direction != "" and direction not in OrderDir.CHOICES:
            raise ValueError(f"order_dir должен быть один из {OrderDir.CHOICES}")
        if order_type != "" and order_type not in OrderType.CHOICES:
            raise ValueError(f"order_type должен быть один из {OrderType.CHOICES}")
        if order_tpsl != "" and order_tpsl not in OrderTPSL.CHOICES:
            raise ValueError(f"order_tpsl должен быть один из {OrderTPSL.CHOICES}")
        self.__direction: str = direction
        self.__order_type: str = order_type
        self.__order_tpsl: str = order_tpsl
        self.__volume: Decimal = volume
        self.__rate: Decimal = rate
        self.__order_id: str = order_id
        self.__fee_value: Decimal = fee_value

    def __eq__(self, other):
        if self.order_id != "":
            return self.order_id == other.order_id
        else:
            return (self.__direction == other.direction
                    and self.__volume == other.volume
                    and self.__rate == other.rate
                    and self.__order_type == other.order_type
                    and self.__order_tpsl == other.order_tpsl)

    def __bool__(self) -> bool:
        """Возвращает True если в результате анализа требуется создание ордера, иначе - False"""
        return self.__volume != Decimal('0')

    # region ========== Properties ==========
    def is_empty(self):
        """Возвращает True если ордер пустой"""
        return self.__volume == Decimal('0')

    def clear(self):
        self.__direction = ""
        self.__order_type = ""
        self.__volume = Decimal('0')
        self.__rate = Decimal('0')
        self.__order_id = ""
        self.__fee_value = Decimal('0')

    @property
    def direction(self):
        """Направление ордера: buy/sell"""
        return self.__direction

    @property
    def order_type(self):
        """Направление ордера: buy/sell"""
        return self.__order_type

    @property
    def order_tpsl(self):
        """Признак TP/SL"""
        return self.__order_tpsl

    @property
    def volume(self):
        """Размер ордера. volume < 0 - short, volume > 0 - long, volume == 0 - позицию не открывать."""
        return self.__volume

    @volume.setter
    def volume(self, volume: Decimal):
        self.__volume = volume

    @property
    def rate(self):
        """Цена, по которой открывать ордер. rate == 0 - по текущей рыночной, иначе - лимитный ордер"""
        return self.__rate

    @rate.setter
    def rate(self, rate: Decimal):
        self.__rate = rate

    @property
    def order_id(self):
        """Order_id полученный на бирже. Идентификатор ордера на бирже."""
        return self.__order_id

    @order_id.setter
    def order_id(self, val: str):
        self.__order_id = val

    @property
    def fee_value(self):
        """Размер комиссии за исполнение ордера"""
        return self.__fee_value

    @fee_value.setter
    def fee_value(self, val: Decimal):
        self.__fee_value = val
    # endregion

    def get_dct(self) -> {}:
        return {
            'direction': str(self.direction),
            'order_type': self.order_type,
            'volume': str(self.volume),
            'rate': str(self.rate),
            'order_id': self.order_id,
            'fee_value': str(self.fee_value)
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.__direction = json_obj['direction']
        self.__order_type = json_obj['order_type']
        self.__volume = Decimal(json_obj['volume'])
        self.__rate = Decimal(json_obj['rate'])
        self.__order_id = json_obj['order_id']
        self.__fee_value = Decimal(json_obj['fee_value'])
