from decimal import *
from asgiref.sync import sync_to_async
from django.db.models import F
from django.contrib.auth.models import User
from telegram import Update
from telegram.ext import CallbackContext, ConversationHandler
from core.models import Deal
from core.models import UserWallet
from core.models import WalletTransaction
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
from core.common.trade_logic import Source
# import core.common.constants as constants
# from django.db import transaction
import logging
logger = logging.getLogger(__name__)


async def do_deposit(update: Update, context: CallbackContext):
    try:
        await sync_to_async(WalletTransaction.process_transaction_from_raw)(context.user_data['user'],
                                                                            context.user_data['wallet'],
                                                                            Decimal(context.user_data['volume']),
                                                                            deal=None,
                                                                            trade=None,
                                                                            source=Source.TELEGRAM,
                                                                            save_all_changed_objs=True)
        await context.bot.send_message(update.effective_chat.id, "Транзакция пополнения депозита успешно создана",
                                       reply_markup=keyboards.kb_man_deposit)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END


async def do_withdrawal(update: Update, context: CallbackContext):
    try:
        await sync_to_async(WalletTransaction.process_transaction_from_raw)(context.user_data['user'],
                                                                            context.user_data['wallet'],
                                                                            Decimal(-1*context.user_data['volume']),
                                                                            deal=context.user_data['deal_id'],
                                                                            trade=None,
                                                                            source=Source.TELEGRAM,
                                                                            save_all_changed_objs=True)
        await context.bot.send_message(update.effective_chat.id, "Транзакция по выводу средств успешно создана",
                                       reply_markup=keyboards.kb_man_deposit)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END


async def check_open_positions(update: Update, context: CallbackContext):
    try:
        def load_deals():
            w = context.user_data['wallet']
            if type(w) is str:
                user: User = context.user_data['user']
                wallet: UserWallet = UserWallet.objects.filter(coin__ticker=w, user=user).first()
                if wallet is None:
                    raise Exception(f"Кошелек {w} у пользователя {user.username} не существует!")
            elif type(w) is UserWallet:
                wallet = w
            else:
                raise Exception(f"Неизвестный тип объекта wallet: {str(type(w))}")
            volume = context.user_data['volume']
            _deals = Deal.objects.annotate(deal_volume=F('volume_open') - F('volume_close'))\
                                 .select_related('coin_pair', 'coin_pair__coin_base', 'portfolio') \
                                 .filter(portfolio__user=context.user_data['user'],
                                         coin_pair__coin_base=wallet.coin,
                                         active=True)
            _deals_count = len(_deals)
            if _deals_count == 1:
                first_deal = _deals.first()
                return _deals, _deals_count, first_deal
            else:
                return _deals, _deals_count, None

        deals, deals_count, deal = await sync_to_async(load_deals)()
        if deals_count == 0:
            context.user_data['deal_id'] = 0
            return await do_withdrawal(update, context)
        elif deals_count == 1:
            context.user_data['deal_id'] = deal.id
            return await do_withdrawal(update, context)
        else:
            return "choose_deal"
    except Exception as ex:
        await bot_helpers.log_error_reply_message(ex, update, keyboards.kb_man_deposit)
        return ConversationHandler.END
