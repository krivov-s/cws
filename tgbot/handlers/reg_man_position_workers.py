from decimal import *
from asgiref.sync import sync_to_async
from telegram import Update
from telegram.ext import CallbackContext, ConversationHandler
from django.db import transaction
from core.common import trade_logic
from core.models import UserExchange
from core.models import UserPortfolio
from core.models import Trade
from core.models import Deal
import tgbot.bot_keyboards as keyboards
from tgbot import bot_helpers
# from core.redis import redis_global as redis_server
# import core.common.constants as constants
# from django.db import transaction
import logging
logger = logging.getLogger(__name__)


async def add_position(update: Update, context: CallbackContext):
    try:
        context.user_data['trade_dir'] = Trade.ORDER_DIR_BUY
        context.user_data['trade_type'] = Trade.ORDER_TYPE_OPEN
        await sync_to_async(_build_and_process_trade)(context)
        await context.bot.send_message(update.effective_chat.id, "Позиция успешно создана", reply_markup=keyboards.kb_man_positions)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def mod_position_add_trade(update: Update, context: CallbackContext):
    try:
        deal_id = context.user_data['deal_id']
        context.user_data['coin_pair'] = await sync_to_async(Deal.get_symbol)(deal_id)
        await sync_to_async(_build_and_process_trade)(context)
        await context.bot.send_message(update.effective_chat.id, "Трейд добавлен",
                                       reply_markup=keyboards.kb_man_positions)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def mod_position_del_trade(update: Update, context: CallbackContext):
    try:
        # Удаляется последний трейд, при условии что он создан вручную.
        def get_trade() -> Trade:
            return Trade.objects.select_related('deal__coin_pair',
                                                'exchange', 'exchange__user',
                                                'deal__coin_pair__coin_base',
                                                'deal__coin_pair__coin_quote')\
                                          .filter(deal_id=context.user_data['deal_id'])\
                                          .order_by("-trade_time").first()

        last_trade: Trade = await sync_to_async(get_trade)()
        if last_trade is not None:
            if last_trade.source == trade_logic.Source.TELEGRAM:
                # msg = f"Трейд {last_trade.deal.coin_pair.symbol} от {last_trade.trade_time} объем {last_trade.volume:n} "
                msg = f"{last_trade} "
                await sync_to_async(trade_logic.delete_trade)(last_trade)
                msg += "успешно удален. Сделка пересчитана."
            else:
                msg = "Последний трейд по позиции не был введен вручную. Его удаление и перерасчет сделки невозможно."
            await context.bot.send_message(update.effective_chat.id, msg,
                                           reply_markup=keyboards.kb_man_positions)
        else:
            msg = f"Странная ошибка: у выбранной позиции не найдено ни одного трейда!"
            logger.warning(msg)
            await context.bot.send_message(update.effective_chat.id, msg,
                                           reply_markup=keyboards.kb_man_positions)
            return ConversationHandler.END
        # context.user_data['user'] = TelegramUser.get_django_user(tg_user_id)
        # context.user_data['operation'] = update.message.text
        # context.user_data['route'] = reg_man_position_routes.ROUTES[update.message.text]
        # context.user_data['current_state'] = "start"
        # return await bot_helpers.process_route(update, context)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def mod_position_comment(update: Update, context: CallbackContext):
    try:
        def set_deal_comment():
            deal_id = context.user_data['deal_id']
            comment = context.user_data['comment']
            deal = Deal.objects.get(id=deal_id)
            deal.comment = comment
            deal.save()

        await sync_to_async(set_deal_comment)()
        await context.bot.send_message(update.effective_chat.id, f"Комментарий изменен",
                                       reply_markup=keyboards.kb_man_positions)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update)
        return ConversationHandler.END


async def del_position(update: Update, context: CallbackContext):
    try:
        # tg_user_id = update.effective_user.id
        deal_id = context.user_data['deal_id']
        await sync_to_async(trade_logic.delete_whole_deal)(deal_id)
        await context.bot.send_message(update.effective_chat.id, "Сделка полностью удалена.",
                                       reply_markup=keyboards.kb_man_positions)
        # context.user_data['user'] = TelegramUser.get_django_user(tg_user_id)
        # context.user_data['operation'] = update.message.text
        # context.user_data['route'] = reg_man_position_routes.ROUTES[update.message.text]
        # context.user_data['current_state'] = "start"
        # return await bot_helpers.process_route(update, context)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update)
        return ConversationHandler.END


async def move_whole_position(update: Update, context: CallbackContext):
    try:
        # tg_user_id = update.effective_user.id
        deal_id = context.user_data['deal_id']
        portfolio_id_1 = context.user_data['portfolio_id_1']
        portfolio_id_2 = context.user_data['portfolio_id_2']
        if portfolio_id_1 == portfolio_id_2:
            await context.bot.send_message(update.effective_chat.id, "Выбран один и тот же порфель. Перенос не требуется.",
                                           reply_markup=keyboards.kb_man_positions)
        else:
            await sync_to_async(trade_logic.move_whole_deal)(deal_id, portfolio_id_2)
            await context.bot.send_message(update.effective_chat.id, "Перенос сделки успешно выполнен.",
                                           reply_markup=keyboards.kb_man_positions)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


async def move_part_position(update: Update, context: CallbackContext):
    try:
        # tg_user_id = update.effective_user.id
        deal_id = context.user_data['deal_id']
        portfolio_id_1 = context.user_data['portfolio_id_1']
        portfolio_id_2 = context.user_data['portfolio_id_2']
        trade_count = context.user_data['trade_count']

        try:
            trade_count = int(trade_count)
            if trade_count <= 0:
                raise ValueError
        except ValueError:
            await context.bot.send_message(update.effective_chat.id, "Задано некорректное количество трейдов для переноса.",
                                           reply_markup=keyboards.kb_man_positions)
            return ConversationHandler.END

        if portfolio_id_1 == portfolio_id_2:
            await context.bot.send_message(update.effective_chat.id, "Выбран один и тот же порфель. Перенос не требуется.",
                                           reply_markup=keyboards.kb_man_positions)
            return ConversationHandler.END

        for i in range(trade_count):
            new_trade: Trade = await sync_to_async(trade_logic.move_last_deal_trade)(deal_id, portfolio_id_2)
            msg = f"Трейд объемом {new_trade.volume}, дата трейда: {new_trade.trade_time}"
            await context.bot.send_message(update.effective_chat.id, msg, reply_markup=keyboards.kb_man_positions)
        return ConversationHandler.END
    except Exception as ex:
        await bot_helpers.log_error_and_message(ex, update, keyboards.kb_man_positions)
        return ConversationHandler.END


def _build_and_process_trade(context):
    exchange = UserExchange.objects.get(id=context.user_data['exchange_id'])
    portfolio = UserPortfolio.objects.get(id=context.user_data['portfolio_id'])
    trade, arr_to_save = trade_logic.process_trade(exchange, portfolio,
                                                   context.user_data['coin_pair'],
                                                   "",
                                                   context.user_data['date'],
                                                   context.user_data['volume'],
                                                   context.user_data['trade_dir'],
                                                   context.user_data['trade_type'],
                                                   context.user_data['rate'],
                                                   Decimal(0),
                                                   "",
                                                   trade_logic.Source.TELEGRAM)
    # Сохраняем ордер в БД со всем проверками
    if len(arr_to_save) > 0:
        if trade is not None and trade.volume > 0:
            trade_logic.save_trade(arr_to_save, inform_redis_new_pair_if_found=True)
        else:
            raise Exception("Странная ошибка: нулевая сумма трейда.")
