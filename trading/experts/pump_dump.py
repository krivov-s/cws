from django.conf import settings

from core.common.classes import OrderDir, OrderType
from trading.experts.base_expert import BaseExpert
from trading.experts.base import Timeframe, Bar
from trading.experts.exchange_order import ExchangeOrder
from core.models import UserExchange, CoinPair, Trade
from decimal import Decimal
# import pandas as pd
# import pandas_ta as pta
# from core.redis import redis_global as redis_server

import logging
logger = logging.getLogger(__name__)


class ExpPumpDump(BaseExpert):
    """Класс эксперта, реализующего алгоритм поиска пампов/дампов и открытия по ним позиций.
    На каждом баре постоянно завешивается ордер на открытие позиции или на TP.

    **Ордер на открытие позиции** - на величину +/-PUMP_DUMP_PRC от цены закрытия текущего бара но **при условии**,
    что на последних PUMP_DUMP_BARS не было пампа (для лонга) или дампа (для шорта). Таким образом пытаемся исключить
    короткие сквизы вверх/вниз, на которых входить в позицию невыгодно, поскольку на их откате идет просто компенсация
    выплеска, и потом цена может просто развернуться.

    **Ордер на закрытие позиции** - на величину +/-TAKE_PROFIT_1_PCT от стоимости позиции

    В режиме симуляции достижение цены открытия/закрытия позиции анализируется в _on_process_intermediate_kline,
    в реальной торговле - лимтные ордера отработает биржа.

    На каждом следующем баре проверяется, если ордер на открытие не сработал - он пересчитывается
    и передвигается с учетом вновь поступившего бара
    """

    def __init__(self,
                 symbol: str,
                 exchange: UserExchange,
                 timeframe: str = Timeframe.m5,
                 telegram_chat_id: str = "",
                 send_info_every_bar: bool = False,
                 log_decision_process: bool = False):
        super().__init__(symbol, exchange, timeframe, telegram_chat_id, send_info_every_bar, log_decision_process)

        self.ORDER_SIZE_INCR_PRC: Decimal = Decimal(20.0)
        """% увеличения размера ордера при усреднении"""

        self.PRICE_CHANGE_AVG_PRC: Decimal = Decimal(0.7)
        """% изменения цены для усреднения позиции"""

        self.ORDER_SIZE_PRC: Decimal = Decimal(10.0)
        """Базовый размер ордера (% от депо)"""

        self.PUMP_DUMP_PRC: Decimal = Decimal(0.7)
        """% изменения цены для входа в сделку (pump/dump). Если изменение цены за PUMP_DUMP_BARS свечей 
        цена изменилась больше/меньше PUMP_DUMP_PRC - считаем что это памп/дамп"""

        self.PUMP_DUMP_BARS: int = 2
        """Кол-во баров для определения изм. цены для входа в сделку (pump/dump) **СЧИТАЯ СВЕЧУ, 
        КОТОРАЯ СЕЙЧАС НАЧНЕТ РИСОВАТЬСЯ!!!**. Это важно, поскольку на момент вызова analyze_bar у нас завершилась
        свеча, и должна быть коррекция отложенных ордеров: т.е. срабатывание ордера будет происходить
        на следующей свече! 
        Если изменение цены за PUMP_DUMP_BARS свечей цена изменилась больше/меньше PUMP_DUMP_PRC - считаем что это памп/дамп"""

        self.TAKE_PROFIT_1_PCT: Decimal = Decimal(2.5)
        """Уровень 1-го take_profut-а (% от цены открытия позиции)"""

        self.TAKE_PROFIT_1_VOLUME_PCT: Decimal = Decimal(100)
        """% от позиции, который должен закрыться по 1-му ТП"""

        self.TAKE_PROFIT_2_PCT: Decimal = Decimal(3.5)
        """Уровень 2-го take_profut-а (% от цены открытия позиции)"""

        self.TAKE_PROFIT_2_VOLUME_PCT: Decimal = Decimal(100)
        """% от ОСТАВШЕЙСЯ позиции, который должен закрыться по 2-му ТП"""

        self.TAKE_PROFIT_3_PCT: Decimal = Decimal(5.0)
        """Уровень 3-го take_profut-а (% от цены открытия позиции)"""

        self.TAKE_PROFIT_2_VOLUME_PCT: Decimal = Decimal(100)
        """% от ОСТАВШЕЙСЯ позиции, который должен закрыться по 3-му ТП"""

        self.STOP_LOSS_PCT: Decimal = Decimal(10.0)
        """Уровень stop_loss (% от цены открытия позиции)"""
        # self.EXIT_CANDLES_COUNT = 4
        # """Количество подряд свечей, противоположных тренду, для закрытия позиции"""
        #
        # self.TRADE_VALUE_QUOTE_COIN: Decimal = Decimal(100)
        # """ Фиксированная сумма в котируемой монете, используемая для открытия позиции"""
        #
        # self.TAKE_PROFIT_1_BREAK_EVEN: bool = False
        # """Перевод сделки в безубыток после 1-го take_profut-а"""
        #

        # region === Вспомогательные переменные ===
        self.__best_open_long_price = Decimal('0')
        self.__best_open_short_price = Decimal('0')
        self.__depo_condition: bool = False
        self.__base_long_condition: bool = False
        self.__base_short_condition: bool = False
        self.__long_condition: ExchangeOrder = ExchangeOrder()
        self.__short_condition: bool = False

        self.__tp1: bool = False
        self.__tp2: bool = False
        self.__tp3: bool = False

        # endregion

    # region ========== Вспомогательные расчетные методы ==========
    def __calc_pump_prc(self, bar_from: int, bar_to: int) -> Decimal:
        """Рассчитывает % изменения цены между заданными барами от открытия первого бара до максимума последнего.
        Если роста не было - возвращает 0, иначе - пололжительное значение.

        :param bar_from: номер бара от которого считать
        :param bar_to: номер бара, до которого считать. 0 - текущий.
        :return: % роста или 0, если роста не было
        """
        bar_from: Bar = self._get_bar(bar_from)
        bar_to: Bar = self._get_bar(bar_to)
        if bar_from.open < bar_to.high:
            return round((bar_to.high - bar_from.open) / bar_from.open * Decimal(100.0), settings.DIGITS_IN_COINS)
        else:
            return Decimal(0)

    def __calc_dump_prc(self, bar_from: int, bar_to: int) -> Decimal:
        """Рассчитывает % изменения цены между заданными барами от открытия первого бара до минимума последнего.
        Если падения не было - возвращает 0, иначе - отрицательное значение.

        :param bar_from: номер бара от которого считать
        :param bar_to: номер бара, до которого считать. 0 - текущий.
        :return: % падения (отрицательное значение %) или 0, если падения не было
        """
        bar_from: Bar = self._get_bar(bar_from)
        bar_to: Bar = self._get_bar(bar_to)
        if bar_from.open > bar_to.low:
            return round((bar_to.low - bar_from.open) / bar_from.open * Decimal(100.0), settings.DIGITS_IN_COINS)
        else:
            return Decimal(0)

    def __calc_price_to_open_long_on_dump(self):
        if self.PUMP_DUMP_BARS == 1:
            return self.current_bar.close * (1 - self.PUMP_DUMP_PRC / 100)
        else:
            bar_from: Bar = self._get_bar(self.PUMP_DUMP_BARS - 2)
            return bar_from.open * (1 - self.PUMP_DUMP_PRC/100)

    def __calc_price_to_open_short_on_pump(self):
        if self.PUMP_DUMP_BARS == 1:
            return self.current_bar.close * (1 + self.PUMP_DUMP_PRC / 100)
        else:
            bar_from: Bar = self._get_bar(self.PUMP_DUMP_BARS - 2)
            return bar_from.open * (1 + self.PUMP_DUMP_PRC/100)

    def __calc_long_condition(self):
        ra: ExchangeOrder = ExchangeOrder(direction=OrderDir.BUY,
                                          order_type=OrderType.OPEN,
                                          order_tpsl="",
                                          volume=self.base_order_sum,
                                          rate=self.__calc_price_to_open_long_on_dump())
        # при дозакупке нужно сравнить цену закупки с лучшей ценой закупки, если разница меньше PUMP_DUMP_PRC - не докупать.
        # вполне могло произойти, что на предыдущем баре сработал ордер и цена закупки уже была значительно ниже текущей
        if self.__best_open_long_price > Decimal('0'):
            # TODO: реализовать дополнительно увеличение PUMP_DUMP_PRC при каждом последующем усреднении,
            #  по аналогии с размером ордера
            next_step_price = self.__best_open_long_price * (1 - self.PUMP_DUMP_PRC / Decimal('100'))
            if ra.rate > next_step_price:
                ra.clear()
        # TODO: проверить нормально ли отслеживается факт пампа перед текущим дампом
        if self.PUMP_DUMP_BARS == 1:
            prc_prev_pump = self.__calc_pump_prc(0, 0)
        else:
            prc_prev_pump = self.__calc_pump_prc(2 * self.PUMP_DUMP_BARS - 3, self.PUMP_DUMP_BARS - 2)

        if prc_prev_pump > self.PUMP_DUMP_PRC / Decimal('2'):
            # Если предыдущий памп больше чем половина от нужного дампа - пропускаем этот дамп
            ra.clear()
        return ra

    def __calc_short_condition(self):
        ra: ExchangeOrder = ExchangeOrder(direction=OrderDir.SELL,
                                          order_type=OrderType.OPEN,
                                          order_tpsl="",
                                          volume=self.base_order_sum,
                                          rate=self.__calc_price_to_open_short_on_pump())
        # при дозакупке нужно сравнить цену закупки с __best_open_short_price, если разница меньше PUMP_DUMP_PRC -
        # не усредняться: вполне могло произойти, что на предыдущем баре сработал ордер и цена продажи уже была
        # значительно выше текущей
        if self.__best_open_short_price > Decimal('0'):
            # TODO: реализовать дополнительно увеличение PUMP_DUMP_PRC при каждом последующем усреднении,
            #  по аналогии с размером ордера
            next_step_price = self.__best_open_short_price * (1 + self.PUMP_DUMP_PRC / Decimal('100'))
            if ra.rate < next_step_price:
                ra.clear()
        # TODO: проверить нормально ли отслеживается факт пампа перед текущим дампом
        if self.PUMP_DUMP_BARS == 1:
            prc_prev_dump = self.__calc_dump_prc(0, 0)
        else:
            prc_prev_dump = self.__calc_dump_prc(2 * self.PUMP_DUMP_BARS - 3, self.PUMP_DUMP_BARS - 2)

        if prc_prev_dump < self.PUMP_DUMP_PRC / Decimal('2'):
            # Если предыдущий дамп больше чем половина от нужного пампа - пропускаем этот памп
            ra.clear()
        return ra

    # endregion

    # region ========== Переопределенные виртуальные методы ==========
    def _check_expert_params(self):
        if self.PUMP_DUMP_BARS < 1:
            raise ValueError("Параметр PUMP_DUMP_BARS должен быть >= 1 бару")
        if self.PUMP_DUMP_PRC <= Decimal('0'):
            raise ValueError("Параметр PUMP_DUMP_PRC должен быть > 0%")
        if self.ORDER_SIZE_INCR_PRC < Decimal('0'):
            raise ValueError("Параметр ORDER_SIZE_INCR_PRC должен быть >= 0%")
        if self.PRICE_CHANGE_AVG_PRC < Decimal('0'):
            raise ValueError("Параметр PRICE_CHANGE_AVG_PRC должен быть >= 0%")
        if self.ORDER_SIZE_PRC <= Decimal('0'):
            raise ValueError("Параметр ORDER_SIZE_PRC должен быть > 0%")
        if self.TAKE_PROFIT_1_PCT <= Decimal('0'):
            raise ValueError("Параметр TAKE_PROFIT_1_PCT должен быть > 0%")
        if self.TAKE_PROFIT_1_VOLUME_PCT <= Decimal('0'):
            raise ValueError("Параметр TAKE_PROFIT_1_VOLUME_PCT должен быть > 0%")

    def _required_history_bars(self) -> int:
        return self.PUMP_DUMP_BARS * 2

    def _calculate_indicators(self) -> bool:
        if len(self._quotes) < self._required_history_bars():
            self._debug_print("Недостаточно данных для расчета индикаторов")
            return False

        return True

    def _on_before_analyze_bar(self):
        """Обнуляем все переменные, которые были рассчитаны на предыдущем баре"""
        super()._on_before_analyze_bar()
        self.__depo_condition: bool = False
        self.__base_short_condition: bool = False
        self.__base_long_condition: bool = False
        self.__short_condition: bool = False
        self.__long_condition: bool = False

    def _on_after_analyze_bar(self):
        super()._on_after_analyze_bar()

    def _check_close_long(self) -> ExchangeOrder:
        return ExchangeOrder()

    def _check_close_short(self) -> ExchangeOrder:
        return ExchangeOrder()

    def _check_open_long(self) -> ExchangeOrder:
        # Формируем все необходимые для работы впомогательные переменные, просчитываем условия
        if self.depo > self.base_order_sum:
            base_long_condition = (self.TRADE_LONG is True #  and self.__depo_condition
                                   and (self.__best_open_long_price == Decimal('0')
                                        or self.current_bar.close < self.__best_open_long_price)
                                   )
            if base_long_condition is True:
                return self.__calc_long_condition()

        return ExchangeOrder()

    def _check_open_short(self) -> ExchangeOrder:
        # Формируем все необходимые для работы впомогательные переменные, просчитываем условия
        if self.depo > self.base_order_sum:
            base_short_condition = (self.TRADE_SHORT is True #  and self.__depo_condition
                                    and (self.__best_open_short_price == Decimal('0')
                                         or self.current_bar.close > self.__best_open_short_price)
                                    )
            if base_short_condition is True:
                return self.__calc_short_condition()

        return ExchangeOrder()

    def _on_process_intermediate_kline(self, op: Decimal, hi: Decimal, lo: Decimal, cl: Decimal, vol: Decimal):
        """Метод обработки промежуточных изменений котировки. На этапе отладки отслеживаем и фиксируем промежуточные TP"""
        if self.simulate is False:
            return

        # В режиме симуляции проверяем, а на сработал ли наш TP или ордер на дозакупку, если сработал - учитываем это


    # endregion
