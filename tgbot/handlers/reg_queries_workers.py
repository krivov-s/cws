import datetime

from asgiref.sync import sync_to_async
from telegram import Update
from telegram.ext import CallbackContext, ConversationHandler
from django.conf import settings
from core.redis.redis_global import server as redis_server
from core.redis.redis_helpers import RMessageQueryPosition
from core.redis.redis_helpers import RMessageQueryPNL
from core.redis.redis_helpers import RMessageQueryReport
from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL
from tgbot.bot_helpers import translate as _T
import tgbot.bot_keyboards as keyboards


async def do_query_position(update: Update):
    user_id = update.effective_user.id
    query = update.callback_query
    symbol = query.data
    chat_id = query.message.chat_id

    request = RMessageQueryPosition()
    request.tg_user_id = user_id
    request.tg_chat_id = chat_id
    request.symbol = symbol
    request.action = RMessageQueryPosition.ACTION_QUERY
    await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_POSITIONS, request.get_json())

    return ConversationHandler.END

async def do_request_pnl(update: Update, context: CallbackContext):
    # query = update.callback_query
    chat_id = update.effective_chat.id
    msg = RMessageQueryPNL()
    msg.tg_chat_id = chat_id
    msg.tg_user_id = update.effective_user.id
    subject_type = context.user_data['subject_type']
    # Сравниваем непосредственно с константами поскольку знаем, что данные приходили из inline-меню
    # Если бы это были обычные кнопки - пришлось бы сравнивать с переводами.
    if subject_type == Words.PORTFOLIO.name:
        # PNL по портфелю
        msg.portfolio_id = context.user_data['portfolio_id']
    elif subject_type == Words.COIN.name:
        # PNL по монете
        msg.coin_id = context.user_data['coin_id']
    elif subject_type == Words.ALL_COINS.name:
        # PNL по всем монетам
        msg.coin_id = "*"
    else:
        await update.get_bot().sendMessage(update.effective_chat.id, _T(update, Words.ERROR))
        return ConversationHandler.END

    interval = context.user_data['interval']
    msg.interval = interval
    if interval == Words.DATES.name:
        dt = context.user_data['date_1']
        if type(dt) is datetime.datetime:
            msg.date_1 = dt.strftime('%Y-%m-%d %H:%S')
        else:
            msg.date_1 = dt
        dt = context.user_data['date_2']
        if type(dt) is datetime.datetime:
            msg.date_2 = dt.strftime('%Y-%m-%d %H:%S')
        else:
            msg.date_2 = dt

    # if query is not None:
    #     await query.edit_message_reply_markup(reply_markup=None)
        # Нужно отправить сообщение чтобы установить корневое меню
        # await update.message.reply_text("...", reply_markup=keyboards.root.buttons(update))
        # await update.get_bot().edit_message_reply_markup(chat_id, update.message.id, )

    await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_PNL, msg.get_json())

    return ConversationHandler.END


async def do_request_report(update: Update, context: CallbackContext):
    # query = update.callback_query
    # chat_id = query.message.chat_id if query.message is not None else 0
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    msg = RMessageQueryReport()
    msg.tg_chat_id = chat_id
    msg.tg_user_id = user_id
    msg.report_name = context.user_data['report_name']
    msg.coin = context.user_data['coin']
    msg.interval = context.user_data['interval']
    msg.date_1 = context.user_data['date_1']
    msg.date_2 = context.user_data['date_2']
    await sync_to_async(redis_server.lpush)(settings.REDIS_QUEUE_ASK_REPORT, msg.get_json())
    # await query.answer()
    # await query.edit_message_text(text=query.message.text + " => ДА")
    # if chat_id != 0:
    #     await bot_app.bot.send_message(chat_id=chat_id, text="Запрос на подготовку отправлен.", reply_markup=keyboards.kb_root)
    return ConversationHandler.END
