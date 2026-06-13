from datetime import datetime
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.test import TestCase
from django.contrib.auth.models import User
from common_lib import security
from tgbot.models import TelegramUser
from core.models import UserPortfolio, UserExchange, WalletTransaction, UserWallet
from core.models import Coin, CoinPair
from core.models import Trade
from core.models import Deal
from core.common import trade_logic


class TestTradeLogic(TestCase):

    user = None
    portf_1 = None
    portf_2 = None
    exch = None

    def __init__(self, method_name):
        super().__init__(method_name)
        self.deal_1 = None
        self.deal_2 = None
        self.trade_1 = None
        self.trade_2 = None
        self.trade_3 = None

    @classmethod
    def setUpTestData(cls):
        ret, TestTradeLogic.user = security.check_create_user('test', 'test', 111111)
        assert (ret is True)

        TestTradeLogic.portf_1 = UserPortfolio()
        TestTradeLogic.portf_1.name = "Спекулятивный"
        TestTradeLogic.portf_1.user = TestTradeLogic.user
        TestTradeLogic.portf_1.save()

        TestTradeLogic.portf_2 = UserPortfolio()
        TestTradeLogic.portf_2.name = "Долгосрочный"
        TestTradeLogic.portf_2.user = TestTradeLogic.user
        TestTradeLogic.portf_2.save()

        TestTradeLogic.exch = UserExchange()
        TestTradeLogic.exch.user = TestTradeLogic.user
        TestTradeLogic.exch.name = settings.EXCHANGE_OKX
        TestTradeLogic.exch.default_portfolio = TestTradeLogic.portf_1
        TestTradeLogic.exch.is_active = True
        TestTradeLogic.exch.save()

        WalletTransaction.process_transaction_from_raw(TestTradeLogic.user, "usdt", Decimal(1000), None, None,
                                                       trade_logic.Source.MANUAL, True)

    def setUp(self):
        settings.LOG_LEVEL = 'DEBUG'

    def tearDown(self):
        pass

    def test_core(self):
        # Проверяем результаты загрузки начальных данных
        self.check_initial_data()
        # Проверяем работу с позициями (трейдами, сделками, кошельками)
        self.check_port_1()
        self.check_port_2()
        self.check_del_trade()
        self.check_move_single_trade()
        self.check_move_whole_deal()
        self.check_delete_whole_deal()
        self.check_complex_trade()

    def check_port_1(self):
        pf = TestTradeLogic.portf_1
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 1, 10, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.005, 25000, "btc", 0.0001)
        self.assertTrue(type(trade) is Trade)
        self.assertEquals(len(arr_to_save), 7, "При первом сохранении на чистой базе создается всего 7 объектов")
        deal = trade.deal
        self.assertEquals(float(deal.volume), 0.0049, "С учетом комиссии позиция должна быть 0,0049")
        self.assertEquals(round(float(deal.rate_open), 2), 25510.20, "Цена закупки по сделке = 25510.20")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.0049, "Кошелек BTC = 0.0049")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 875.0, "Кошелек USDT = 1000-125=875")

        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 2, 10, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.01, 24500, "btc", 0.0001)
        self.assertTrue(type(trade) is Trade)
        self.assertEquals(len(arr_to_save), 6, "При повторном сохранении пары уже существуют")
        deal.refresh_from_db()
        self.assertEquals(deal.id, trade.deal_id, "Должна быть та же самая сделка")
        self.assertEquals(float(deal.volume), 0.0148, "С учетом комиссии позиция должна быть 0,0049+0,0099=0.0148")
        self.assertEquals(round(float(deal.rate_open), 2), 25000.00, "Цена закупки по сделке = 25000.00")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.0148, "Кошелек BTC = 0,0049+0,0099=0.0148")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 630.0, "Кошелек USDT = 875-245=630")

        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 3, 10, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.015, 24200, "btc", 0.0001)
        self.assertTrue(type(trade) is Trade)
        self.assertEquals(len(arr_to_save), 6, "При повторном сохранении пары уже существуют")
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.0297, "С учетом комиссии позиция должна быть 0,0148+0,0149=0.0297")
        self.assertEquals(round(float(deal.rate_open), 2), 24680.13, "Цена закупки по сделке = 24680.13")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.0297, "Кошелек BTC = 0,0148+0,0149=0.0297")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 267.0, "Кошелек USDT = 630-262=267")

        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 4, 10, 0, 0), Trade.ORDER_DIR_SELL, "btc/usdt", 0.012, 26500, "usdt", 1)
        self.assertTrue(type(trade) is Trade)
        self.assertEquals(len(arr_to_save), 6, "При повторном сохранении пары уже существуют")
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.0177, "С учетом комиссии позиция должна быть 0.0177")
        self.assertEquals(round(float(deal.pnl), 2), 20.84, "Pnl по сделке = 20.84")
        self.assertEquals(round(float(deal.rate_open), 2), 24680.13, "Цена закупки по сделке = 24680.13, при продаже не меняется")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.0177, "Кошелек BTC = 0.0177")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 584.0, "Кошелек USDT = 584")

        try:
            trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 5, 10, 0, 0), Trade.ORDER_DIR_SELL, "btc/usdt", 0.018, 26500, "usdt", 1)
            self.assertTrue(False, "Трейд не должен был сохраниться, т.к. ни в одной существующей сделки нет столько монет")
        except Exception as ex:
            str_err = str(ex)
            self.assertGreater(str_err.find("не удалось найти подходящую активную сделку для трейда"), 0, "Ожидалось что не удалось найти подходящую сделку для трейда.")

        self.deal_1 = deal
        print(f"Test {self.check_port_1.__name__} completed")

    def check_port_2(self):
        pf = TestTradeLogic.portf_2
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 1, 10, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.001, 26000, "btc", 0.00001)
        self.assertTrue(type(trade) is Trade)
        deal = trade.deal
        self.assertEquals(float(deal.volume), 0.00099, "С учетом комиссии позиция должна быть 0.00099")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.01869, "Кошелек BTC = 0.01869")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 558.0, "Кошелек USDT = 558.0")

        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 1, 11, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.005, 25500, "btc", 0.00005)
        self.assertTrue(type(trade) is Trade)
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.00594, "С учетом комиссии позиция должна быть 0.00594")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.02364, "Кошелек BTC = 0.02364")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 430.5, "Кошелек USDT = 430.5")

        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 4, 12, 0, 0), Trade.ORDER_DIR_SELL, "btc/usdt", 0.003, 26500, "usdt", 0.1)
        self.assertTrue(type(trade) is Trade)
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.00294, "С учетом комиссии позиция должна быть 0.00294")
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.02064, "Кошелек BTC = 0.02064")
        self.assertEquals(float(deal.wallet_coin_quote.balance), 509.9, "Кошелек USDT = 509.9")
        self.assertEquals(round(float(deal.pnl), 2), 1.87, "Pnl по сделке = 1.87")

        self.deal_2 = deal
        print(f"Test {self.check_port_2.__name__} completed")

    def check_del_trade(self):
        pf = TestTradeLogic.portf_1
        deal = self.deal_1
        deal.refresh_from_db()

        save_deal_volume = deal.volume
        save_deal_rate = deal.rate_open
        save_deal_pnl = deal.pnl
        save_wallet_btc = deal.wallet_coin_base.balance

        # Создание и удаление сделки на покупку
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 4, 10, 0, 0), Trade.ORDER_DIR_BUY, "btc/usdt", 0.01, 26500, "btc", 0.0001)
        self.assertTrue(type(trade) is Trade)
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.0276)
        self.assertEquals(round(float(deal.rate_open), 2), 25428.93)
        self.assertEquals(float(deal.wallet_coin_base.balance), 0.03054)
        self.assertEquals(deal.pnl, save_deal_pnl)

        trade_logic.delete_trade(trade)
        deal.refresh_from_db()
        self.assertEquals(deal.volume, save_deal_volume)
        self.assertEquals(round(deal.rate_open, 2), round(save_deal_rate, 2))
        self.assertEquals(deal.wallet_coin_base.balance, save_wallet_btc)
        self.assertEquals(deal.pnl, save_deal_pnl)

        # Создание и удаление сделки на продажу
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 5, 4, 10, 0, 0), Trade.ORDER_DIR_SELL, "btc/usdt", 0.01, 26500, "usdt", 1)
        self.assertTrue(type(trade) is Trade)
        deal.refresh_from_db()
        self.assertEquals(float(deal.volume), 0.0077)
        self.assertEquals(round(deal.rate_open, 2), Decimal('24680.13'))
        self.assertEquals(deal.wallet_coin_base.balance, Decimal('0.01064'))
        self.assertEquals(round(deal.pnl, 2), Decimal('38.04'))

        trade_logic.delete_trade(trade)
        deal.refresh_from_db()
        self.assertEquals(deal.volume, save_deal_volume)
        self.assertEquals(round(deal.rate_open, 2), round(save_deal_rate, 2))
        self.assertEquals(deal.wallet_coin_base.balance, save_wallet_btc)
        self.assertEquals(deal.pnl, save_deal_pnl)

        print(f"Test {self.check_del_trade.__name__} completed")

    def check_move_single_trade(self):
        pf1 = TestTradeLogic.portf_1
        pf2 = TestTradeLogic.portf_2
        # Перенос более раннего трейда в более поздний портфель - нельзя
        try:
            trade_logic.move_last_deal_trade(self.deal_1, pf2.id)
            self.assertTrue(False, "Перенос более ранней сделки в более поздний портфель не должен был состояться")
        except Exception as ex:
            str_err = str(ex)
            self.assertGreater(str_err.find("не удалось найти подходящую активную сделку для трейда"), 0, "Ожидалось что не удалось найти подходящую сделку для трейда.")
        # Перенос более позднего трейда в более ранний портфель - норм
        trade_logic.move_last_deal_trade(self.deal_2, pf1.id)
        self.deal_1.refresh_from_db()
        self.deal_2.refresh_from_db()
        # Проверяем сделку 1
        self.assertEquals(float(self.deal_1.volume), 0.0147, "Позиция по сделке 1 должна быть 0.0147")
        self.assertEquals(round(float(self.deal_1.pnl), 2), 26.20, "Pnl по сделке 1 должен измениться = 26.20")
        # Проверяем сделку 2
        self.assertEquals(float(self.deal_2.volume), 0.00594, "Позиция по сделке 2 должна быть 0.00594")
        self.assertEquals(round(float(self.deal_2.pnl), 2), 0.0, "Pnl по сделке 2 должен обнулиться")
        # Проверяем кошельки - д.б. без изменений
        self.assertEquals(float(self.deal_1.wallet_coin_base.balance), 0.02064, "Кошелек BTC = 0.02064, без изменений")
        self.assertEquals(float(self.deal_1.wallet_coin_quote.balance), 509.9, "Кошелек USDT = 509,9, без изменений")

        # Возвращаем трейд обратно
        trade_logic.move_last_deal_trade(self.deal_1, pf2.id)
        self.deal_1.refresh_from_db()
        self.deal_2.refresh_from_db()
        # Проверяем сделку 1
        self.assertEquals(float(self.deal_1.volume), 0.0177, "С учетом комиссии позиция должна быть 0.0177")
        self.assertEquals(round(float(self.deal_1.pnl), 2), 20.84, "Pnl по сделке = 20.84")
        # Проверяем сделку 2
        self.assertEquals(float(self.deal_2.volume), 0.00294, "Позиция по сделке 2 должна быть 0.00294")
        self.assertEquals(round(float(self.deal_2.pnl), 2), 1.87, "Pnl по сделке = 1.87")

        self.assertEquals(float(self.deal_2.wallet_coin_base.balance), 0.02064, "Кошелек BTC = 0.02064, без изменений")
        self.assertEquals(float(self.deal_2.wallet_coin_quote.balance), 509.9, "Кошелек USDT = 509,9, без изменений")

        print(f"Test {self.check_move_single_trade.__name__} completed")

    def check_move_whole_deal(self):
        trade_logic.move_whole_deal(self.deal_2.id, TestTradeLogic.portf_1.id)
        self.deal_1.refresh_from_db()
        try:
            self.deal_2.refresh_from_db()
            self.assertTrue(False, "Сделка deal_2 должна была удалиться после переноса!")
        except Deal.DoesNotExist:
            pass
        self.assertEquals(float(self.deal_1.volume), 0.02064, "После объединения позиция должна быть 0.02064")
        self.assertEquals(round(float(self.deal_1.pnl), 2), 25.32, "После объединения Pnl по сделке = 25.32")
        self.assertEquals(round(float(self.deal_1.rate_open), 2), 24972.01, "После объединения Pnl по сделке = 24972.01")
        self.assertEquals(float(self.deal_2.wallet_coin_base.balance), 0.02064, "Кошелек BTC = 0.02064, без изменений")
        self.assertEquals(float(self.deal_2.wallet_coin_quote.balance), 509.9, "Кошелек USDT = 509.9, без изменений")

        print(f"Test {self.check_move_whole_deal.__name__} completed")

    def check_delete_whole_deal(self):
        pf = TestTradeLogic.portf_2
        self.assertEquals(float(self.deal_2.wallet_coin_quote.balance), 509.9, "Кошелек USDT = 509.9")
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 1, 10, 0, 0), Trade.ORDER_DIR_BUY, "eth/usdt", 0.05, 2000, "eth", 0.0001)
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 2, 10, 0, 0), Trade.ORDER_DIR_BUY, "eth/usdt", 0.1, 1900, "eth", 0.0001)
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 3, 10, 0, 0), Trade.ORDER_DIR_SELL, "eth/usdt", 0.02, 2050, "usdt", 1)
        trade, arr_to_save = self.add_trade(pf, datetime(2023, 6, 3, 10, 0, 0), Trade.ORDER_DIR_BUY, "eth/usdt", 0.03, 1950, "eth", 0.0001)
        self.assertEquals(round(float(trade.deal.volume), 4), 0.1597)
        self.assertEquals(round(float(trade.deal.wallet_coin_base.balance), 4), 0.1597)
        self.assertEquals(round(float(trade.deal.wallet_coin_quote.balance), 2), 201.40)
        deal = trade.deal
        wallet_eth = trade.deal.wallet_coin_base
        wallet_usdt = trade.deal.wallet_coin_quote

        trade_logic.delete_whole_deal(deal.id)

        try:
            deal.refresh_from_db()
            self.assertTrue(False, "Сделка должна была удалиться после переноса!")
        except Deal.DoesNotExist:
            pass
        wallet_eth.refresh_from_db()
        wallet_usdt.refresh_from_db()
        self.assertEquals(float(wallet_usdt.balance), 509.9, "Кошелек USDT = 509.9, без изменений")
        self.assertEquals(float(wallet_eth.balance), 0.0, "Кошелек ETH = 0, т.к. сделку целиком удалилии")

        print(f"Test {self.check_delete_whole_deal.__name__} completed")

    def check_complex_trade(self):
        pf_1 = TestTradeLogic.portf_1
        pf_2 = TestTradeLogic.portf_2
        wt, arr_obj = WalletTransaction.process_transaction_from_raw(TestTradeLogic.user, "usdc", Decimal(2000), None, None,
                                                       trade_logic.Source.MANUAL, True)
        # Кошелек USDC
        w_usdc: UserWallet = wt.wallet
        self.assertEquals(float(w_usdc.balance), 2000.0, "Кошелек USDC = 2000")

        trade, arr_to_save = self.add_trade(pf_1, datetime(2023, 6, 3, 10, 0, 0), Trade.ORDER_DIR_BUY, "sol/usdc", 0.2, 1900, "sol", 0.0000)
        w_usdc.refresh_from_db()
        # Кошелек SOL
        w_sol: UserWallet = trade.deal.wallet_coin_base
        deal_solusdc_pf_1: Deal = trade.deal

        deal_solusdc_pf_1.refresh_from_db()
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.2, "Объем сделки по SOL в pf1 = 0.2")
        self.assertEquals(float(w_sol.balance), 0.2, "Кошелек SOL = 0.2")
        self.assertEquals(float(w_usdc.balance), 1620.0, "Кошелек USDC = 1620")

        trade, arr_to_save = self.add_trade(pf_1, datetime(2023, 6, 3, 10, 2, 0), Trade.ORDER_DIR_BUY, "sol/usdc", 0.5, 2000, "sol", 0.0000)
        deal_solusdc_pf_1.refresh_from_db()
        w_sol.refresh_from_db()
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.7, "Объем сделки по SOL в pf1 = 0.7")
        self.assertEquals(float(w_sol.balance), 0.7, "Кошелек SOL = 0.7")

        wt, arr_obj = WalletTransaction.process_transaction_from_raw(TestTradeLogic.user, "sol", Decimal(0.5), None, None,
                                                       trade_logic.Source.MANUAL, True)
        deal_solusdc_pf_1.refresh_from_db()
        w_sol.refresh_from_db()
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.7, "Объем сделки по SOL в pf1 = 0.7")
        self.assertEquals(float(w_sol.balance), 1.2, "Кошелек SOL = 1.2")

        trade, arr_to_save = self.add_trade(pf_2, datetime(2023, 6, 3, 10, 4, 0), Trade.ORDER_DIR_BUY, "sol/usdc", 0.3, 1800, "sol", 0.0000)
        deal_solusdc_pf_2: Deal = trade.deal
        deal_solusdc_pf_2.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        w_sol.refresh_from_db()
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.7, "Объем сделки по SOL в pf1 = 0.7")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.3, "Объем сделки по SOL в pf1 = 0.3")
        self.assertEquals(float(w_sol.balance), 1.5, "Кошелек SOL = 1.5")

        w_usdc.refresh_from_db()
        self.assertEquals(float(w_usdc.balance), 80.0, "Кошелек USDC = 80.0")
        self.assertEquals(float(w_sol.balance), 1.5, "Кошелек SOL = 1.5")

        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.7, "Объем сделки по SOL в pf1 = 0.7")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.3, "Объем сделки по SOL в pf2 = 0.3")

        # А теперь заряжаем сделки по покупке PROS за SOL
        # 1. За счет остатка депозита SOL => 0.2 SOL
        trade, arr_to_save = self.add_trade(pf_1, datetime(2023, 6, 3, 11, 0, 0), Trade.ORDER_DIR_BUY, "pros/sol", 200, 0.001, "pros", 0.0000)
        deal_prossol_pf_1: Deal = trade.deal
        w_pros: UserWallet = deal_prossol_pf_1.wallet_coin_base
        deal_prossol_pf_1.refresh_from_db()
        w_sol.refresh_from_db()
        w_pros.refresh_from_db()
        deal_solusdc_pf_2.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        self.assertEquals(float(w_sol.balance), 1.3, "Кошелек SOL = 1.3")
        self.assertEquals(float(w_pros.balance), 200, "Кошелек PROS = 200")
        self.assertEquals(float(w_sol.amount_depo), 0.3, "Пока берем из депозита SOL amount_depo = 0.3")
        self.assertEquals(float(w_sol.amount_used), 0.0, "Перепродано SOL = 0.0, пока берем из депозита")
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.7, "Объем сделки по SOL в pf1 = 0.7")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.3, "Объем сделки по SOL в pf2 = 0.3")


        trade, arr_to_save = self.add_trade(pf_2, datetime(2023, 6, 3, 12, 0, 0), Trade.ORDER_DIR_BUY, "pros/sol", 500, 0.001, "pros", 0.0000)
        deal_prossol_pf_2: Deal = trade.deal
        w_sol.refresh_from_db()
        w_pros.refresh_from_db()
        deal_solusdc_pf_2.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        deal_prossol_pf_1.refresh_from_db()
        deal_prossol_pf_2.refresh_from_db()
        self.assertEquals(float(w_sol.balance), 0.8, "Кошелек SOL = 0.8")
        self.assertEquals(float(w_pros.balance), 700, "Кошелек PROS = 700")
        self.assertEquals(float(w_sol.amount_depo), 0.0, "Депозит по SOL закончился, amount_depo = 0.0")
        self.assertEquals(float(w_sol.amount_used), 0.2, "Перепродано SOL = 0.2")
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.56, "Объем сделки по SOL в pf1 = 0.56 (-0.14)")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.24, "Объем сделки по SOL в pf2 = 0.24 (-0.06)")
        trade_to_del: Trade = trade

        # Проверка влияния на сделки
        self.assertEquals(float(deal_prossol_pf_1.volume), 200, "Объем сделки по PROS в pf1 = 200")
        self.assertEquals(float(deal_prossol_pf_2.volume), 500, "Объем сделки по PROS в pf2 = 500")

        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.56, "Объем сделки по SOL в pf1 = 0.56")
        self.assertEquals(float(deal_solusdc_pf_1.volume_used), 0.14, "Объем SOL, использованный для покупки PROS в pf1 = 0.14")

        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.24, "Объем сделки по SOL в pf2 = 0.24")
        self.assertEquals(float(deal_solusdc_pf_2.volume_used), 0.06, "Объем SOL, использованный для покупки PROS в pf2 = 0.06")

        trade, arr_to_save = self.add_trade(pf_2, datetime(2023, 6, 3, 13, 0, 0), Trade.ORDER_DIR_BUY, "atom/sol", 500, 0.001, "atom", 0.0000)
        deal_atomsol_pf_2: Deal = trade.deal
        w_atom: UserWallet = deal_atomsol_pf_2.wallet_coin_base
        w_sol.refresh_from_db()
        w_atom.refresh_from_db()
        deal_solusdc_pf_2.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        deal_prossol_pf_1.refresh_from_db()
        deal_prossol_pf_2.refresh_from_db()
        deal_atomsol_pf_2.refresh_from_db()
        self.assertEquals(float(w_sol.balance), 0.3, "Кошелек SOL = 0.3")
        self.assertEquals(float(w_atom.balance), 500, "Кошелек ATOM = 500")
        self.assertEquals(float(w_sol.amount_used), 0.7, "Перепродано SOL = 0.7")

        # Проверка влияния на сделки
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.21, "Объем сделки по SOL в pf1 = 0.21")
        self.assertEquals(float(deal_solusdc_pf_1.volume_used), 0.49,
                          "Объем SOL из сделки в pf1, использованный для покупки PROS и ATOM = 0.14")

        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.09, "Объем сделки по SOL в pf2 = 0.24")
        self.assertEquals(float(deal_solusdc_pf_2.volume_used), 0.21,
                          "Объем SOL из сделки в pf2, использованный для покупки PROS и ATOM = 0.06")

        # На эту сделку уже не должно хватить свободных средств
        try:
            trade, arr_to_save = self.add_trade(pf_2, datetime(2023, 6, 3, 13, 15, 0), Trade.ORDER_DIR_BUY, "atom/sol", 500, 0.001, "atom", 0.0000)
            self.assertTrue(False, "Сделка не должна была создаться!")
        except Exception as ex:
            str_err = str(ex)
            self.assertGreater(str_err.find("недостаточно средств в кошельке монеты SOL"), 0,
                               "Сделка не должна была создаться из-за нехватки средств в кошельке SOL.")

        # self.assertEquals(float(deal_prossol_pf_1.volume), 200, "Объем сделки по PROS в pf1 = 200")
        # self.assertEquals(float(deal_prossol_pf_2.volume), 500, "Объем сделки по PROS в pf2 = 500")
        # self.assertEquals(float(deal_solusdc_pf_1.volume), 0.56, "Объем сделки по SOL в pf1 = 0.56")
        # self.assertEquals(float(deal_solusdc_pf_1.volume_used), 0.06, "Объем SOL, использованный для покупки PROS в pf2 = 0.06")

        # Проверка удаления трейда PROS/SOL на 500PROS/0.5 SOL
        deal_del: Deal = trade_to_del.deal
        deal_del.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        deal_solusdc_pf_2.refresh_from_db()
        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.21, "Объем сделки по SOL в pf1 до удаления трейда = 0.21")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.09, "Объем сделки по SOL в pf1 до удаления трейда = 0.09")

        trade_logic.delete_trade(trade_to_del)

        w_sol.refresh_from_db()
        w_pros.refresh_from_db()
        deal_solusdc_pf_1.refresh_from_db()
        deal_solusdc_pf_2.refresh_from_db()
        self.assertEquals(float(w_sol.balance), 0.8, "Кошелек SOL = 0.8")
        self.assertEquals(float(w_pros.balance), 200, "Кошелек PROS = 200")
        self.assertEquals(float(w_sol.amount_depo), 0.3, "SOL amount_depo = 0.3, при откате сделки делается полный возврат всего")
        self.assertEquals(float(w_sol.amount_used), 0.5, "SOL amount_used = 0.5, при откате сделки делается полный возврат всего")

        self.assertEquals(float(deal_solusdc_pf_1.volume), 0.35, "Объем сделки по SOL в pf1 после удаления трейда = 0.35")
        self.assertEquals(float(deal_solusdc_pf_2.volume), 0.15, "Объем сделки по SOL в pf2 после удаления трейда = 0.15")

        print(f"Test {self.check_complex_trade.__name__} completed")

    def check_initial_data(self):
        self.assertTrue(type(self.user) is User)
        self.assertEquals(Coin.objects.first().ticker, "USDT")
        self.assertEquals(User.objects.count(), 1, "Кол-во пользователей должно быть = 1")
        self.assertEquals(TelegramUser.objects.count(), 1, "Кол-во пользователей телеграмм должно быть = 1")

        print(f"Test {self.check_initial_data.__name__} completed")

    def add_trade(self, portfolio, tradetime, direction, pair, volume, rate, fee_coin, fee_value):
        # fee_coin = "btc" if direction == Trade.ORDER_DIR_BUY else "usdt"
        # fee_value = 0.0001 if direction == Trade.ORDER_DIR_BUY else 1
        return trade_logic.process_trade(TestTradeLogic.exch, portfolio,
                                         pair,
                                         "",
                                         tradetime,
                                         Decimal(volume),
                                         direction,
                                         Trade.ORDER_TYPE_OPEN if direction == Trade.ORDER_DIR_BUY else Trade.ORDER_TYPE_CLOSE,
                                         rate,
                                         Decimal(fee_value),
                                         str(fee_coin),
                                         trade_logic.Source.MANUAL,
                                         True,
                                         True)
