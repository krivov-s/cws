from django.conf import settings
from django.db import models
from django.db.models import UniqueConstraint
from .coin import Coin
import re
# from crum import get_current_user
# from django.contrib.auth.models import User
# from datetime import datetime


class CoinPair(models.Model):
    """
    Запись о торговом инструменте (symbol, ticket).
    """

    # region === Определение полей ===
    # Основная монета сделки (которую покупаем/продаем)
    coin_base = models.ForeignKey(to=Coin, related_name='deals_coin_base', on_delete=models.RESTRICT, null=False,
                                  verbose_name="Базовая монета")
    # Котируемая монета сделки (в которой выражается курс, как правило - USDT)
    coin_quote = models.ForeignKey(to=Coin, related_name='deals_coin_quote', on_delete=models.RESTRICT, null=False,
                                   verbose_name="Котируемая монета")
    # Биржа, с которой нужно забирать котировки для этой пары
    quote_exchange = models.CharField(max_length=64, choices=settings.SUPPORTED_EXCHANGE_NAMES, verbose_name="Источник котировок")

    creation_time = models.DateTimeField(auto_now_add=True, verbose_name="Время создания")
    modification_time = models.DateTimeField(auto_now=True, verbose_name="Время изменения")

    class Meta:
        verbose_name = "Торговая пара (инструемнт)"
        # indexes = [
        #     models.Index(fields=['coin_base', 'coin_quote'])
        # ]
        constraints = [
            UniqueConstraint(fields=['coin_base', 'coin_quote'], name='Уникальный торговая пара'),
        ]

    # endregion

    def __str__(self):
        if self.pk is not None:
            s_name = f"Торговая пара id={self.pk} {self.symbol}"
        else:
            s_name = f"Новая торговая пара {self.symbol}"

        return s_name

    @property
    def symbol(self):
        """
        Торговая пара (символ), обычно в формате BTC/USDT
        :return: торговая пара (символ) в виде строки
        """
        if self.coin_base is not None and self.coin_quote is not None:
            return self.coin_base.ticker + "/" + self.coin_quote.ticker
        else:
            return ""


    @staticmethod
    def get_coin_pair(symbol: str, raise_exception_if_not_found = True):
        """
        Получение торговой пары по символу
        :param symbol: Символ в формате BTC/USDT
        :param raise_exception_if_not_found: Если True - при отсутствии пары генерится Exception, иначе - возврат None
        :return: CoinPair or None
        """
        coin_base_ticker, coin_quote_ticker = CoinPair.extract_coins(symbol)
        try:
            return CoinPair.objects.get(coin_base__name=coin_base_ticker, coin_quote__name=coin_quote_ticker)
        except CoinPair.DoesNotExist as e:
            if raise_exception_if_not_found is True:
                raise Exception(f"Торговая пара {symbol} не существует: {e}")
            else:
                return None
        except Exception as e:
            raise Exception(f"Ошибка при поиске торговой пары по символу: {e}")

    def set_coins(self, coin_pair: str):
        """
        Вспомогательный метод. Разбивиает пару на отдельные тикеры, читает их из БД
        При отсутствии монет - создает их, автором объекта указывается пользователь из аргумента user
        """
        coin_base_ticker, coin_quote_ticker = CoinPair.extract_coins(coin_pair)

        self.coin_base = Coin.check_add_coin(coin_base_ticker)
        self.coin_quote = Coin.check_add_coin(coin_quote_ticker)

    @staticmethod
    def extract_coins(coin_pair: str) -> (str,str):
        """
        Разделение символа торговой пары на два тикера
        Разделителем может быть символ '/' или '-'
        :param coin_pair:
        :return:
        """

        pairs = re.split("/|-", coin_pair)
        # pairs = coin_pair.split("/")
        if len(pairs) != 2:
            raise Exception(f"Передана некорректная пара {coin_pair}")
        coin_base_ticker = pairs[0].upper()
        coin_quote_ticker = pairs[1].upper()
        return coin_base_ticker, coin_quote_ticker

    def save(self, *args, **kwargs):
        # try:
        #     self.__on_before_save()
        # except AttributeError:
        #     pass
        super().save(*args, **kwargs)
