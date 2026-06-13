from django.test import TestCase
# from django.test import SimpleTestCase
from core.reports import simple


class TestReports(TestCase):
    def setUp(self):
        # Установки запускаются перед каждым тестом
        pass

    def tearDown(self):
        # Очистка после каждого метода
        pass

    def test_get_simple_position_report(self):
        rep = simple.get_pair_open_positions("BTC/USDT", "480840630")

