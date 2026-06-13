import datetime
from decimal import *
from django.conf import settings
from django.db import models
from django.db import transaction
from django.contrib.auth.models import User
from .user_wallet import UserWallet
from .deal import Deal
from .trade import Trade
import json
# from django.db.models import F, Sum  # , Q
# from .coin import Coin
# from .coin_pair import CoinPair
# from .user_portfolio import UserPortfolio
# from .user_exchange import UserExchange
# from core.redis.redis_global import get_quote
# from datetime import datetime, timezone
# from django.db.models import QuerySet
# from datetime import datetime
# from core.redis import redis_global as redis_server
# from crum import get_current_user
# from django.conf import settings
# from .coin import Coin

import logging
logger = logging.getLogger(__name__)


class WalletTransactionType:
    DEPOSIT = 'deposit'  # без сделки и трейда
    """Транзакция на депозит средств. Не связана ни со сделкой, ни с трейдом"""

    WITHDRAWAL = 'withdrawal'  # без трейда, может быть сделка
    """Транзакция на вывод средств. Может быть связана с одной или более сделкой, на которой в момент вывода 
    есть средства. После вывода баланс кошелька уменьшается, а у затронутых сделок на эту сумму прописывается 
    атрибут volume_withdrawal. Если сделок несколько - доля списания на каждую сделку рассчитывается 
    пропорционально объемам"""

    OPEN_POSITION = 'open_position'  # deal is None, trade is not None
    """Тип транзакции для базовой монеты. При покупке (когда открывается длинная позиция) в кошельке фиксируется
    та сумма, которая была получена за счет открытой сделки. Потенциально, при закрытии сделки, эта сумма 
    с кошелька будет списана. Или же она может быть списана во внешний мир безвозвратно. 
    Эта сумма является условно обремененной сделкой. Если монеты из этой суммы будут использоваться для 
    покупки других монет, необходимо будет это отмечать и в сделках - источниках данной суммы в атрибуте 
    volume_used, чтобы корректно рассчитывался общий PnL портфеля"""

    USE_COINS = 'use_coins'  # deal is None, trade is not None
    """Тип транзакции для котируемой монеты. При покупке базовой монеты за котируемую в кошельке фиксируется
    та сумма, которая ушла в покупку другой монеты (в сделку). Потенциально (в случае положительной сделки)
    при закрытии сделки эта сумма вместе с PnL вернется в этот кошелек."""

    UNDEF = 'undefined'


class TouchDealsBuilder:
    def __init__(self):
        self.dct_val = {}

    def get_json(self):
        return json.dumps(self.dct_val)

    def set_value(self, deal_id: int, volume_used: Decimal = 0, volume_withdrawal: Decimal = 0):
        self.dct_val[deal_id] = {'volume_used': str(volume_used), 'volume_withdrawal': str(volume_withdrawal)}

    def add_value(self, deal_id: int, volume_used: Decimal = 0, volume_withdrawal: Decimal = 0):
        old_val = self.dct_val[deal_id]
        vu = Decimal(old_val['volume_used'])
        vw = Decimal(old_val['volume_withdrawal'])
        vu += volume_used
        vw += volume_withdrawal
        self.set_value(deal_id, vu, vw)

class WalletTransaction(models.Model):
    """Запись о транзакции по кошельку пользователя (депозит/списание)"""

    transaction_time = models.DateTimeField(blank=False, default=datetime.datetime.utcnow, verbose_name="Время транзакции")
    """Дата/время движения по кошельку (при наличии трейда - привязывается к дате/времени трейда)"""

    # region === Определение полей ===
    wallet = models.ForeignKey(to=UserWallet, related_name='wallet_transactions', on_delete=models.RESTRICT, null=False, verbose_name="Кошелек")

    # deal = models.ForeignKey(to=Deal, related_name='wallet_deals', on_delete=models.RESTRICT, null=True, verbose_name="Сделка")
    # """Сделка - устанавливается если вывод во внешний кошелек затрагивал какую-либо сделку."""

    trade = models.ForeignKey(to=Trade, related_name='wallet_trades', on_delete=models.RESTRICT, null=True, verbose_name="Трейд")
    """Если движение по кошельку возникает в результате какого либо трейда - он прописывается в поле trade"""

    volume = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Объем транзакции")
    """Объем транзакции. Если положительный - зачисление, отрицательный - списание"""

    comment = models.CharField(max_length=1024, blank=True, null=False, default='', verbose_name="Примечание")

    source = models.CharField(max_length=64, blank=True, null=True, default="", verbose_name="Источник")
    """Откуда в базу пришла транзакция (загрузка данных/биржа/ручной ввод и др.)"""

    transaction_type = models.CharField(max_length=64, blank=False, null=False, default=WalletTransactionType.UNDEF, verbose_name="Тип транзакции")
    """Тип транзакции определяется автоматически на этапе ее создания и сохраняется для обеспечения возможности последующего отката"""

    amount_depo = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="На депозит")
    """Средства из транзакции, которые пошли в раздел депозита кошелька"""

    amount_trades = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="На открытые позиции")
    """Средства из транзакции, которые пошли в раздел открытых позиций по кошельку"""

    amount_used = models.DecimalField(max_digits=24, decimal_places=9, default=0, verbose_name="Перепродано")
    """Средства из транзакции, которые пошли в раздел перепроданных средств из числа поступивших в кошелек по результатам открытия сделок"""

    touched_deals_json = models.CharField(max_length=1024, blank=True, null=False, default="", verbose_name="Затронутые сделки")
    """JSON с указанием id сделок и изменений, которые были сделаны в них данной транзакцией. Используется для отката транзакции.
    По сути это - расшифровка суммы self.amount_used"""

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Транзакция кошелька"
        # indexes = [
        #     models.Index(fields=['coin_pair_id']),
        #     models.Index(fields=['portfolio_id']),
        # ]
    # endregion

    def __str__(self):
        if self.pk is not None:
            s_name = f"Транзакция по кошельку "
        else:
            s_name = "Новая транзакция по кошельку "
        if self.wallet is not None:
            s_name += f"{self.wallet.coin.ticker}:{self.wallet.user.username} "
        s_name += str(self.volume)
        return s_name

    @classmethod
    def create(cls):
        wt = cls()
        wt.transaction_time = datetime.datetime.min
        wt.wallet = None
        wt.trade = None
        wt.volume = Decimal(0)
        wt.comment = ""
        wt.source = ""
        wt.transaction_type = WalletTransactionType.UNDEF
        wt.amount_depo = Decimal(0)
        wt.amount_trades = Decimal(0)
        wt.amount_used = Decimal(0)
        return wt

    # TODO: Откатывает (удаляет) транзакцию и восстанавливает баланс кошелька с учетом той же логики,
    #  что и при ее сохранении, в т.ч. с учетом распределения/восстановления средств по сделкам.
    #  Скорее всего в транзакции нужно сохранять все вычисленные параметры и суммы, чтобы откатить
    #  именно их, поскольку с течением времени объемы сделок могли измениться.
    def rollback(self):
        str_tr = str(self)
        self.wallet.amount_depo -= self.amount_depo
        self.wallet.amount_trades -= self.amount_trades
        self.wallet.amount_used -= self.amount_used

        if self.wallet.balance < 0:
            str_err = f"Откат транзакции по кошельку {self.wallet.coin.ticker}:{self.wallet.user.username}" \
                      f" на сумму {self.volume} невозможен, т.к. приводит к отрицательному балансу по кошельку."
            raise Exception(str_err)

        arr_objects_to_save = []
        arr_objects_to_save.append(self.wallet)

        if self.touched_deals_json != "":
            touched_deals = json.loads(self.touched_deals_json)
            for touched_deal_id in touched_deals:
                deal_data = touched_deals[touched_deal_id]
                deal = Deal.objects.get(id=touched_deal_id)
                deal.volume_used -= Decimal(deal_data['volume_used'])
                deal.volume_withdrawal -= Decimal(deal_data['volume_withdrawal'])
                arr_objects_to_save.append(deal)

        with transaction.atomic():
            for obj in arr_objects_to_save:
                obj.save()
            self.delete()

    @staticmethod
    def process_transaction_from_raw(user: User, wallet: str | UserWallet,
                                     volume: Decimal, deal: int | Deal | None,
                                     trade: int | Trade | None, source: str,
                                     save_all_changed_objs: bool = True):
        """
        Создание транзакции по кошельку. Могут быть затронуты следюущие объекты:
            - wallet (остаток);
            - coin (может быть создана, как и сам кошелек);
            - deal (при выводе монеты, находящейся в сделке, эта сумма фиксируется в поле deal.volume_withdrawal);
            - ну и собственно создается сама транзакция по кошельку, WalletTransaction
        :param user:
        :param wallet:
        :param volume:
        :param deal: сделка, из которой выводятся средства
        :param trade: трейд, готорый изменяет остаток в кошельке
        :param source: источник, откуда пришла транзакция
        :param save_all_changed_objs:
        :return: (WalletTransaction, arr_objects_to_save)
        """
        volume = round(volume, settings.DIGITS_IN_COINS)
        if volume == 0:
            raise Exception("Создание транзакции с нулевой суммой запрещено!")

        # if deal is not None and volume > 0:
        #     err_msg = "Устанавливается сделка, при этом транзакция > 0 - недопустимое сочетание. " \
        #               "Сделка устанавливается, если осуществляется вывод средств, и эти средства в момент вывода " \
        #               "находятся в сделке. Ситуация когда депонируются деньги в конкретную сделку (монету) пока не реализована."
        #     raise Exception(err_msg)

        logger.debug("Создание транзакции по кошельку (process_transaction_from_raw)")
        arr_objects_to_save = []
        if type(wallet) == str:
            wallet_obj = UserWallet.check_create_wallet(user, wallet, False)
            # Если про создании кошелька создалась новая монета - добавляем ее в массив для записи
            if wallet_obj.coin.pk is None:
                arr_objects_to_save.append(wallet_obj.coin)
        else:
            wallet_obj = wallet

        if volume < 0 and wallet_obj.balance < -1 * volume:
            str_err = f"Недопустимое списание: недостаточно средств в кошельке монеты " \
                      f"{wallet_obj.coin.ticker} ({wallet_obj.balance:n})"
            raise Exception(str_err)

        wt = WalletTransaction.create()
        wt.wallet = wallet_obj
        wt.volume = Decimal(round(volume, settings.DIGITS_IN_COINS))
        wt.source = source
        arr_objects_to_save += wt.process_transaction(deal, trade, save_all_changed_objs)
        return wt, arr_objects_to_save

    def process_transaction(self, deal: int | Deal | None,
                            trade: int | Trade | None,
                            save_all_changed_objs: bool = True) -> []:
        arr_objects_to_save = []
        # ----------------------------------------------------------
        # region ======= Определяем тип создаваемой транзакции ======
        # ----------------------------------------------------------
        # self.transaction_type = WalletTransactionType.UNDEF
        logger.debug("Создание транзакции по кошельку (process_transaction)")

        if type(deal) is int:
            deal = None if deal == 0 else Deal.objects.get(id=deal)

        if type(trade) is int:
            trade = None if trade == 0 else Trade.objects.get(id=trade)

        if deal is not None and trade is not None:
            err_msg = "При создании транзакции по кошельку может быть установлен или трейд или сделка. " \
                      "Трейд устанавливается, если транзакция создается в результате трейда. " \
                      "Сделка устанавливается, если осуществляется вывод средств, и эти средства в момент вывода " \
                      "находятся в сделке."
            raise Exception(err_msg)
        elif deal is None and trade is None:
            self.transaction_type = WalletTransactionType.WITHDRAWAL if self.volume < 0 else WalletTransactionType.DEPOSIT
        elif deal is not None and trade is None:
            if self.volume > 0:
                err_msg = "Устанавливается сделка, при этом транзакция > 0 - недопустимое сочетание. " \
                          "Сделка устанавливается, если осуществляется вывод средств, и эти средства в момент вывода " \
                          "находятся в сделке. Ситуация когда депонируются деньги в конкретную сделку (монету) пока не реализована."
                raise Exception(err_msg)
            else:
                self.transaction_type = WalletTransactionType.WITHDRAWAL
        elif deal is None and trade is not None:
            # Анализируем трейд, сопоставляем с монетой кошелька
            if trade.deal.coin_pair.coin_base_id == self.wallet.coin_id:
                # Транзакция по базовой монете
                self.transaction_type = WalletTransactionType.OPEN_POSITION
            elif trade.deal.coin_pair.coin_quote_id == self.wallet.coin_id:
                # Транзакция по котируемой монете
                self.transaction_type = WalletTransactionType.USE_COINS
            else:
                err_msg = f"{self} === {trade} === Создается транзакция по монете с указанием трейда, " \
                          f"в котором данная монета отсутствует"
                raise Exception(err_msg)
        else:
            raise Exception("Недопустимое сочетание параметров транзакция + trade + deal")
        # endregion ====================================================

        # Если задан трейд:
        if trade is not None:
            # Устанавливаем его, транзакция напрямую зависит от этого трейда
            self.trade = trade
            self.transaction_time = trade.trade_time
        else:
            self.transaction_time = datetime.datetime.now(datetime.timezone.utc)

        # Сразу добавляем в массив для последующей записи измененные / созданные объекты
        arr_objects_to_save.append(self.wallet)
        arr_objects_to_save.append(self)

        # Перерасчитываем общее кол-во монет в кошельке с учетом этой транзакции
        # wallet_obj.balance = round(wallet_obj.balance + Decimal(volume), settings.DIGITS_IN_COINS)

        if self.transaction_type == WalletTransactionType.DEPOSIT:
            # ------------------------------------------------------------------------------------------
            # 1. DEPOSIT. Самый простой вариант, никаких дополнительных действий, просто закидываем деньги в кошелек
            # ------------------------------------------------------------------------------------------
            # Сначала проверим, если часть денег,  ушла в сделки - тогда их можно сразу же восстановить
            self.wallet.amount_depo += self.volume
            self.amount_depo = self.volume
        elif self.transaction_type == WalletTransactionType.WITHDRAWAL:
            # ------------------------------------------------------------------------------------------
            # 2. WITHDRAWAL. Вывод во внешний мир, trade в операции не участвует
            # ------------------------------------------------------------------------------------------
            # Нужно проанализировать остаток и, при необходимости, уменьшить объемы сделок
            # Если задан deal - анализируем только заданную сделку.
            # Если deal не задан - пропорционально уменьшаем со всех сделках
            arr_objects_to_save += self._do_withdrawal(deal, trade)
        elif self.transaction_type == WalletTransactionType.OPEN_POSITION:
            # ------------------------------------------------------------------------------------------
            # 3. OPEN_POSITION.
            # 3.1. Пополнение  кошелька за счет сделки по покупке монеты
            # 3.2. Списание из кошелька при продаже монеты
            # ------------------------------------------------------------------------------------------
            # Нужно проанализировать остаток и, при необходимости, уменьшить объемы сделок
            # Если задан deal - анализируем только заданную сделку.
            # Если deal не задан - пропорционально уменьшаем со всех сделках
            #
            if self.volume > 0:
                # 3.1. Пополнение кошелька - открытие позиции
                self.wallet.amount_trades += self.volume
                self.amount_trades = self.volume
            else:
                # 3.2. Списание из кошелька - закрытие позиции
                if -1 * self.volume > self.wallet.amount_trades:
                    err_msg = f"Попытка списания средств из кошелька транзакцией, связанной с закрытием позиции, " \
                              f"объем которой ({-1 * self.volume}) больше чем доступный остаток средств, полученных " \
                              f"при открытии позиций ({self.wallet.amount_trades})."
                    raise Exception(err_msg)
                else:
                    self.wallet.amount_trades += self.volume  # self.volume < 0, уменьшаем сумму в кошельке
                    self.amount_trades = self.volume
        elif self.transaction_type == WalletTransactionType.USE_COINS:
            # ------------------------------------------------------------------------------------------
            # 4. USE_COINS.
            # 4.1. Списание с кошелька средств на покупку другой монеты
            # 4.2. Пополнение  кошелька при выручке средств от продажи другой монеты
            # ------------------------------------------------------------------------------------------
            # Сначала списываем свободные средства кошелька,
            # потом из сделок по портфелю, в котором находится trade.deal
            # и уже потом из всех остальных сделок пропорционально объему
            if self.volume < 0:
                arr_objects_to_save += self._do_withdrawal(deal, trade)
            else:
                arr_objects_to_save += self._do_replenishment(trade)
        else:
            raise Exception("Не удалось определить корректный тип транзакции")

        logger.debug("Сохранение в цикле и в транзакции всех созданных объектов")
        if save_all_changed_objs:
            with transaction.atomic():
                for obj in arr_objects_to_save:
                    obj.save()
        logger.debug("Сохранение завершено")

        return arr_objects_to_save

    def _do_withdrawal(self,  deal: Deal, trade: Trade) -> []:
        arr_objects_to_save = []

        logger.debug("WalletTransaction::_do_withdrawal")

        # Общая проверка на достаточность средств в кошельке для вывода
        if self.volume >= 0:
            err_msg = f"{self} === Вызван метод {self._do_withdrawal.__name__} при этом сумма транзакции больше нуля"
            raise Exception(err_msg)
        else:
            # Чисто для удобства восприятия - делаем сумму положительной
            volume = round(Decimal(-1 * self.volume), settings.DIGITS_IN_COINS)

        # Переменную вводим для удобства и сокращения записи
        wallet = self.wallet

        if self.transaction_type == WalletTransactionType.WITHDRAWAL:
            if deal is not None:
                # ===== ВЫВОД СРЕДСТВ ИЗ КОНКРЕТНОЙ СДЕЛКИ И ИЗ КОШЕЛЬКА =====
                if volume > deal.volume:
                    str_err = f"Недопустимое списание: размера выбранной позиции ({deal.volume:n}) недостаточно " \
                              f"для вывода средств по транзакции с объемом {volume}. " \
                              f"Выберите другую позицию или раздробите вывод на несколько частей"
                    raise Exception(str_err)
                else:
                    # В сделке помечаем, что часть средств была выведена - нельзя будет продать
                    # В отдельном поле пишем поскольку это теперь не будет совпадать с суммой покупок/продаж по трейдам
                    deal.volume_withdrawal += round(volume, settings.DIGITS_IN_COINS)
                    # Поскольку тип транзакции WITHDRAWAL - уменьшаем значение депозитных средств
                    wallet.amount_depo -= volume
                    self.amount_depo = -1 * volume
                    arr_objects_to_save.append(deal)
            else:
                # Просто вывод средств, без указания конкретной сделки - выполняем распределение суммы
                # 1. Проверяем, если в кошельке есть свободный депозит, не завязанный на сделках - сначала используем его
                volume_to_distribute = volume
                if self.wallet.amount_depo > volume_to_distribute:
                    self.amount_depo = -1 * volume_to_distribute
                    self.wallet.amount_depo -= volume_to_distribute
                    volume_to_distribute = Decimal(0)
                else:
                    volume_to_distribute -= self.wallet.amount_depo
                    self.amount_depo = -1 * self.wallet.amount_depo
                    self.wallet.amount_depo = Decimal(0)
                # 2. Остаток распределяем по открытым позициям
                if volume_to_distribute > 0:
                    arr_objects_to_save += self._debet_distribute(volume_to_distribute)
        elif self.transaction_type == WalletTransactionType.OPEN_POSITION:
            # ===== ВЫВОД СРЕДСТВ С КОШЕЛЬКА ПРИ ЗАКРЫТИИ ПОЗИЦИИ =====
            if volume > wallet.amount_trades:
                raise Exception(f"{self} === недопустимое сочетание параметров: списание с кошелька монет на закрытие "
                                f"позиций в объеме {volume}, при этом объем зафиксированных в кошельке "
                                f"открытых позиций составляет {wallet.amount_trades}")
            if trade is None:
                raise Exception(f"{self} === недопустимое сочетание параметров: списание с кошелька монет на закрытие "
                                f"позиций, при этом в аргументах не передан trade")
            if trade.volume != self.volume:
                raise Exception(f"{self} === недопустимое сочетание параметров: списание с кошелька монет на закрытие "
                                f"позиций, при этом объем трейда {trade.volume} не равен объему транзакции {self.volume}")
            self.amount_trades = -1 * volume
            wallet.amount_trades -= volume
        elif self.transaction_type == WalletTransactionType.USE_COINS:
            # ===== ВЫВОД СРЕДСТВ С КОШЕЛЬКА НА ЗАКУПКУ ДРУГИХ МОНЕТ ПРИ ОТКРЫТИИ ПОЗИЦИИ =====
            if trade is None:
                raise Exception(f"{self} === недопустимое сочетание параметров: списание с кошелька монет на покупку "
                                f"других монет, при этом в аргументах не передан trade")
            # объем вывода должен быть равен trade.volume * trade.rate
            sum_p = round(trade.volume * trade.rate, settings.DIGITS_IN_COINS)
            if sum_p != volume:
                raise Exception(f"{self} === недопустимое сочетание параметров: списание с кошелька монет на покупку "
                                f"других монет: объем списания не равняется сумме покрытия по трейду "
                                f"trade.rate * trade.volume={sum_p} != {volume}")

            if volume > wallet.balance:
                raise Exception(f"{self} {wallet} === недостаточно средств в кошельке для списания суммы транзакции")

            # Сначала списываем свободный остаток, депозит
            volume_to_distribute = volume
            if wallet.amount_depo > volume_to_distribute:
                self.amount_depo = -1 * volume_to_distribute
                wallet.amount_depo -= volume_to_distribute
                volume_to_distribute = Decimal(0)
            else:
                self.amount_depo = -1 * wallet.amount_depo
                volume_to_distribute -= wallet.amount_depo
                wallet.amount_depo = Decimal(0)

            # Если не хватило - распределяем остаток по сделкам
            if volume_to_distribute > 0:
                arr_objects_to_save += self._debet_distribute(volume_to_distribute)
        else:
            raise Exception(f"Передан неподдерживаемый в методе {self._do_withdrawal.__name__} тип транзакции {self.transaction_type}")

        return arr_objects_to_save

    def _debet_distribute(self, volume_to_distribute: Decimal) -> []:
        """Процедура пропорционального уменьшения объемов активных открытых позиций на общую сумму volume_to_distribute
        Процедура техническая, все предварительные проверки делаются до этой процедуры."""
        arr_objects_to_save = []
        wallet: UserWallet = self.wallet    # переменная чисто для удобства

        logger.debug("WalletTransaction::_debet_distribute")

        if self.transaction_type == WalletTransactionType.WITHDRAWAL:
            if volume_to_distribute > wallet.amount_trades:
                raise Exception(f"Невозможно распределить по сделкам сумму {volume_to_distribute} которая больше, "
                                f"чем было куплено монет в кошельке {wallet.amount_trades}")
            else:
                self.amount_trades -= volume_to_distribute
                wallet.amount_trades -= volume_to_distribute
        elif self.transaction_type == WalletTransactionType.USE_COINS:
            if volume_to_distribute > wallet.amount_trades_free:
                raise Exception(f"Невозможно распределить по сделкам сумму {volume_to_distribute} которая больше, "
                                f"чем доступно в кошельке для перепродажи {wallet.amount_trades_free}")
            else:
                self.amount_used += volume_to_distribute
                wallet.amount_used += volume_to_distribute
        else:
            raise Exception(f"Метод {self._debet_distribute.__name__} вызван для "
                            f"недопустимого типа транзакции: {self.transaction_type}")

        logger.debug("Цикл по сделкам, получение общей суммы")
        # И вот здесь уже читаем сделки, которые накапливали нужную монету,
        # и учитываем в них уменьшение суммы на кошельке
        deals = Deal.objects.select_related('wallet_coin_base', 'wallet_coin_base__coin', 'portfolio') \
                            .filter(wallet_coin_base_id=self.wallet_id, active=True)
        # Определяем общий объем открытых позиций volume_total
        volume_total = 0
        for deal in deals:
            volume_total += deal.volume

        if volume_total < volume_to_distribute:
            err_msg = f"{self} Сумма, доступная по всем сделкам на открытие позиций {volume_total} меньше" \
                      f"суммы требуемого распределения {volume_to_distribute}"
            raise Exception(err_msg)

        # Теперь пропорционально распределяем сумму
        rest_to_distribute = volume_to_distribute
        last_deal = None
        touched_deals = TouchDealsBuilder()
        logger.debug("Цикл по сделкам, изменение атрибута volume_used")
        for deal in deals:
            k = deal.volume / volume_total
            s = round(volume_to_distribute * k, settings.DIGITS_IN_COINS)

            if self.transaction_type == WalletTransactionType.USE_COINS:
                if s > deal.volume:
                    rest_to_distribute -= deal.volume
                    deal.volume_used += deal.volume
                    touched_deals.set_value(deal.id, volume_used=deal.volume)
                else:
                    rest_to_distribute -= s
                    deal.volume_used += s
                    touched_deals.set_value(deal.id, volume_used=s)
            else:  # По идее здесь только WalletTransactionType.WITHDRAWAL
                if s > deal.volume:
                    rest_to_distribute -= deal.volume
                    deal.volume_withdrawal += deal.volume
                    touched_deals.set_value(deal.id, volume_withdrawal=deal.volume)
                else:
                    rest_to_distribute -= s
                    deal.volume_withdrawal += s
                    touched_deals.set_value(deal.id, volume_withdrawal=s)

            # Все затронутые сделки сохраняем для записи
            arr_objects_to_save.append(deal)
            last_deal = deal
        # Корректируем последнюю сделку на ошибку округления (если таковая нарисовалась)
        if rest_to_distribute != 0:
            if self.transaction_type == WalletTransactionType.USE_COINS:
                last_deal.volume_used += rest_to_distribute
                touched_deals.add_value(last_deal.id, volume_used=rest_to_distribute)
            else:  # По идее здесь только WalletTransactionType.WITHDRAWAL
                last_deal.volume_withdrawal += rest_to_distribute
                touched_deals.add_value(last_deal.id, volume_withdrawal=rest_to_distribute)

        self.touched_deals_json = touched_deals.get_json()

        return arr_objects_to_save

    def _do_replenishment(self, trade: Trade):
        """Процедура пропорционального восстановления объемов активных открытых позиций на общую сумму
        volume_to_replenish (естесственно, если раньше эти позиции были принудительно уменьшены)"""
        arr_objects_to_save = []
        wallet: UserWallet = self.wallet    # переменная чисто для удобства
        volume_to_replenish = self.volume

        logger.debug("WalletTransaction::_do_replenishment")

        if wallet.amount_used == 0:
            # кошелек не использовался для открытия позиций - всю сумму запихиваем в depo
            self.amount_depo += volume_to_replenish
            wallet.amount_depo += volume_to_replenish
            volume_to_replenish = 0
        else:
            # есть сумма, которая была использована для открытия позиций - восстанавливаем ее в первую очередь
            if volume_to_replenish > wallet.amount_used:
                # По итогам закрытия позиции возвращаются все ранее отданные средства + прибыль
                # Часть суммы уйдет в депозит
                self.amount_depo += (volume_to_replenish - wallet.amount_used)
                wallet.amount_depo += (volume_to_replenish - wallet.amount_used)
                # А восстанавливать нужно весь amount_used
                self.amount_used -= wallet.amount_used
                volume_to_replenish = wallet.amount_used
                wallet.amount_used = 0
            else:
                # В депозит не уйдет ничего, восстанавливать нужно весь volume_to_replenish
                self.amount_used -= volume_to_replenish
                wallet.amount_used -= volume_to_replenish

            # И вот здесь уже читаем сделки, которые накапливали нужную монету,
            # и учитываем в них увеличение суммы на кошельке
            logger.debug("Цикл по сделкам, получение общей суммы")
            deals = Deal.objects.select_related('wallet_coin_base', 'wallet_coin_base__coin', 'portfolio') \
                                .filter(wallet_coin_base_id=self.wallet_id, active=True)

            # Определяем общий объем открытых позиций total_volume_used
            total_volume_used = 0
            for deal in deals:
                total_volume_used += deal.volume_used

            # Теперь пропорционально распределяем сумму
            rest_to_replenish = volume_to_replenish
            touched_deals = TouchDealsBuilder()
            last_deal = None
            logger.debug("Цикл по сделкам, изменение атрибута volume_used")
            for deal in deals:
                k = Decimal(deal.volume_used / total_volume_used)
                s = round(volume_to_replenish * k, settings.DIGITS_IN_COINS)
                if s > deal.volume_used:
                    rest_to_replenish = rest_to_replenish - deal.volume_used
                    touched_deals.set_value(deal.id, volume_used=(Decimal(-1) * deal.volume_used))
                    deal.volume_used = 0
                else:
                    rest_to_replenish -= s
                    deal.volume_used -= s
                    touched_deals.set_value(deal.id, volume_used=(Decimal(-1) * s))
                # Все затронутые сделки сохраняем для записи
                arr_objects_to_save.append(deal)
                last_deal = deal
            # Корректируем последнюю сделку на ошибку округления (если таковая нарисовалась)
            if rest_to_replenish != 0:
                last_deal.volume_used -= rest_to_replenish
                touched_deals.add_value(last_deal.id, volume_used=(Decimal(-1) * rest_to_replenish))

            self.touched_deals_json = touched_deals.get_json()

        return arr_objects_to_save

        # # Анализируем вывод денег с кошелька и с заданной в параметрах сделки:
        # # на заданной открытой позиции должно хватать средств для вывода
        # if self.volume < 0:
        #     if deal is not None and type(deal) is int:
        #         deal = Deal.objects.get(id=deal)
        # else:
        #     # Ситуация когда депонируются деньги в конкретную сделку (монету) пока не рассматривается.
        #     pass
        #

        # # Если задан трейд:
        # if trade is not None:
        #     # Устанавливаем его
        #     self.trade = trade
        #     # А также изменяем значание блокированных средств для монеты coin_base
        #     if trade.deal.coin_pair.coin_base_id == self.wallet.coin_id:
        #         if self.volume > 0:
        #             #  Увеличение баланса за счет покупки базовой монеты
        #             self.wallet.amount_from_trades = round(self.wallet.amount_from_trades + self.volume, settings.DIGITS_IN_COINS)
        #         else:
        #             #  Уменьщение баланса за счет продажи базовой монеты
        #             self.wallet.amount_from_trades = Decimal(0) if -1 * self.volume > self.wallet.amount_from_trades \
        #                                     else round(self.wallet.amount_from_trades + self.volume, settings.DIGITS_IN_COINS)
        #
        #     # Если идет покупка/продажа другой монеты за счет монеты данного кошелька:
        #     if trade.deal.coin_pair.coin_quote_id == self.wallet.coin_id:
        #         if self.volume < 0:
        #             # Уменьшение баланса за счет покупки монеты coin_base
        #             # Нужно проверить наличие свободных средств в кошельке
        #             self.wallet.amount_used = self.wallet.amount_used + -1 * self.volume
        #         else:
        #             #  Увеличение баланса за счет продажи монеты coin_base
        #             if self.volume > self.wallet.amount_used:
        #                 # Если после сделки вернулось монет больше чем было потрачено - дельтку отправляем в раздел depo
        #                 self.wallet.amount_depo = self.wallet.amount_depo + (self.volume - self.wallet.amount_used)
        #                 self.wallet.amount_used = 0
        #             else:
        #                 self.wallet.amount_used = self.wallet.amount_used - self.volume
        #
