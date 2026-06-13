from decimal import Decimal
from django.conf import settings
from django.test import TestCase
from common_lib import security
from core.common import data_loader
from core.models import UserPortfolio, UserExchange, Deal, Trade, WalletTransaction, UserWallet
# from django.db import transaction


class TestDataLoader(TestCase):

    user = None
    portf = None
    exch = None

    def __init__(self, method_name):
        super().__init__(method_name)
        self.user = None
        self.deal_1 = None
        self.deal_2 = None
        self.trade_1 = None
        self.trade_2 = None
        self.trade_3 = None

    @classmethod
    def setUpTestData(cls):
        ret, TestDataLoader.user = security.check_create_user('test', 'test', 111111)
        assert (ret is True)

        TestDataLoader.portf = UserPortfolio()
        TestDataLoader.portf.name = "Спекулятивный"
        TestDataLoader.portf.user = TestDataLoader.user
        TestDataLoader.portf.save()

        TestDataLoader.exch = UserExchange()
        TestDataLoader.exch.user = TestDataLoader.user
        TestDataLoader.exch.name = settings.EXCHANGE_OKX
        TestDataLoader.exch.default_portfolio = TestDataLoader.portf
        TestDataLoader.exch.is_active = True
        TestDataLoader.exch.save()

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def test_general_file(self):
        filename = str(settings.BASE_DIR.joinpath("tests").joinpath("csv").joinpath("test_export.csv"))
        # data_loader.load_deals_general(filename=filename, exch=TestDataLoader.exch, csv_delimeter=";")
        data_loader.load_deals_general(filename=filename, exch=None, csv_delimeter=";", user=TestDataLoader.user)
        w_usdt: UserWallet = UserWallet.objects.filter(coin__ticker='USDT').first()
        self.assertTrue(w_usdt is not None, "Кошелек USDT должен быть создан")
        w_aca: UserWallet = UserWallet.objects.filter(coin__ticker='ACA').first()
        self.assertTrue(w_aca is not None, "Кошелек ACA должен быть создан")
        self.assertEquals(Deal.objects.count(), 2, "Число сделок должно быть 2")
        self.assertEquals(Trade.objects.count(), 5, "Число трейдов должно быть 5")
        self.assertEquals(WalletTransaction.objects.count(), 12, "Число транзакций по кошелькам должно быть 2*5+2=12")
        self.assertEquals(round(w_usdt.balance, 5), round(Decimal(33.0077), 5), "Кошелек USDT баланс = 33.0077")
        self.assertEquals(w_aca.balance, Decimal(0), "Кошелек ACA баланс = 0")
        self.assertEquals(UserExchange.objects.count(),3, "Должно быть создано 3 биржи")
        self.assertEquals(UserPortfolio.objects.count(),2, "Должно быть создано 2 портфеля")

        filename_err_1 = str(settings.BASE_DIR.joinpath("tests").joinpath("csv").joinpath("test_export_err_no_portfolio.csv"))
        # data_loader.load_deals_general(filename=filename, exch=TestDataLoader.exch, csv_delimeter=";")
        try:
            data_loader.load_deals_general(filename=filename_err_1, exch=None, csv_delimeter=";", user=None)
        except Exception as ex:
            self.assertTrue(str(ex).find("Не задан ни tg_user_id ни user")>=0)

        try:
            data_loader.load_deals_general(filename=filename_err_1, exch=None, csv_delimeter=";", user=TestDataLoader.user)
        except Exception as ex:
            self.assertTrue(str(ex).find("Если в строке загрузки указана биржа, должен быть указан и портфель")>=0)


        # print (f"Число транзакций по кошелькам = {WalletTransaction.objects.count()}")
        # for tr in WalletTransaction.objects.all():
        #     print(tr)

        # print (f"Число сделок = {Deal.objects.count()}")
        # print (f"Число трейдов = {Trade.objects.count()}")
        # print(f"Кошелек USDT баланс = {w_usdt.balance}")
        # print(f"Кошелек ACA баланс = {w_aca.balance}")

    def test_binance_data(self):
        """TODO: ПРОВЕРИТЬ: BTC """
        # filename = str(settings.BASE_DIR.joinpath("tests").joinpath("all_in_one_usdt.csv"))
        # filename = str(settings.BASE_DIR.joinpath("tests").joinpath("huobi_all.csv"))
        # filename = str(settings.BASE_DIR.joinpath("tests").joinpath("binance_all.csv"))
        # filename = str(settings.BASE_DIR.joinpath("tests").joinpath("ghst.csv"))
        # filename = str(settings.BASE_DIR.joinpath("tests").joinpath("bal.csv"))
        filename = str(settings.BASE_DIR.joinpath("tests").joinpath("csv").joinpath("mini.csv"))
        # data_loader.load_deals_general(filename=filename, exch=TestDataLoader.exch, csv_delimeter=";")
        settings.DEBUG = True
        data_loader.load_deals_general(filename=filename, exch=None, csv_delimeter=";", user=TestDataLoader.user)

        # for wallet in UserWallet.objects.order_by('coin__ticker'):
        #     sss = f"{wallet} balance = {wallet.balance} = {wallet.amount_depo} + {wallet.amount_trades} - {wallet.amount_used}"
        #     print(sss)
        # print("\n===================\n")
        # print("coin;balance;depo;trades;used")
        # for wallet in UserWallet.objects.order_by('coin__ticker'):
        #     sss = f"{wallet.coin.ticker};{round(wallet.balance,5)};{round(wallet.amount_depo,5)};{round(wallet.amount_trades,5)};{round(wallet.amount_used,5)}"
        #     print(sss)


        # w_usdt: UserWallet = UserWallet.objects.filter(coin__ticker='USDT').first()
        # self.assertTrue(w_usdt is not None, "Кошелек USDT должен быть создан")
        # w_aca: UserWallet = UserWallet.objects.filter(coin__ticker='ACA').first()
        # self.assertTrue(w_aca is not None, "Кошелек ACA должен быть создан")
        # self.assertEquals(Deal.objects.count(), 2, "Число сделок должно быть 2")
        # self.assertEquals(Trade.objects.count(), 5, "Число трейдов должно быть 5")
        # self.assertEquals(WalletTransaction.objects.count(), 12, "Число транзакций по кошелькам должно быть 2*5+2=12")
        # self.assertEquals(round(w_usdt.balance, 5), round(Decimal(33.00769), 5), "Кошелек USDT баланс = 33.00769")
        # self.assertEquals(w_aca.balance, Decimal(0), "Кошелек ACA баланс = 0")
        # self.assertEquals(UserExchange.objects.count(),3, "Должно быть создано 3 биржи")
        # self.assertEquals(UserPortfolio.objects.count(),2, "Должно быть создано 2 портфеля")


        # print (f"Число транзакций по кошелькам = {WalletTransaction.objects.count()}")
        # for tr in WalletTransaction.objects.all():
        #     print(tr)

        # print (f"Число сделок = {Deal.objects.count()}")
        # print (f"Число трейдов = {Trade.objects.count()}")
        # print(f"Кошелек USDT баланс = {w_usdt.balance}")
        # print(f"Кошелек ACA баланс = {w_aca.balance}")
