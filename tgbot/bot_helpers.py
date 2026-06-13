from datetime import datetime, timezone
from dateutil import parser
from django.conf import settings
from telegram.constants import ParseMode
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardMarkup
from telegram.ext import CallbackContext
from telegram.ext import ConversationHandler
from common_lib import security
import core.common.constants as constants
from core.models import Deal
from tgbot.models import TelegramUser
from locales import ids, langs
from locales.ids import Words
from locales.langs import get_all_translations as _T_ALL

# import locales.langs
# from locales import vocabulary

# =============================================================
# !!! Эти импорты удалять нельзя - используются внутри eval !!!
from asgiref.sync import sync_to_async
import tgbot.bot_keyboards as keyboards
from tgbot.bot_keyboards import BotKeyboard
from tgbot.bot_keyboards import BotKeyboardDynamic
# =============================================================

# import asyncio
# from async_eval import eval as eval_async
# from telegram.ext import Application

"""
===== Словарь с маршрутами =====
Выполнение process_route всегда завершается возвратом текстовой строки со следующим шагом.
Наименование текущего шага в маршрутной карте должно совпадать с наименованием шага в карте состояний диалога.
Наименование handler-а может быть одним из трех:
    - строка с наименованием шага в карте состояний диалога
    - конкретный метод, который будет вызван
    - ConversationHandler.END

Если в маршрутной карте указано текстовое название handler-а - то по завершении process_route управление 
будет передано в телеграмм, а бот будет ожидать сообщения или callback-а из меню, которое было сформировано
на основании аргумента маршрутной карты "reply_markup_val"

Если  в маршрутной карте указан вызываемый метод - то по завершении process_route будет вызван этот метод.
Внутри метода можно оставить все то, что было сформировано на базе маршуртной карты, а можно и все заменить.
Этот метод должен вернуть в телеграм название следующего состояния, после чего бот будет ожидать сообщения 
или callback-а.

Шаг "next_state" в маршрутной карте считается следующим шагом по-умолчанию в случае отсутствия ошибок, 
если при вызове process_route не будет явно указан другой шаг. Если в карте должно быть ветвление в завимисомти
от выбора пользователя - конкретные шаги должны быть указаны при вызове process_route (аргумент "next_step") 
"""

import logging
logger = logging.getLogger(__name__)

lang_codes = {}


async def receive_data(update: Update, context: CallbackContext, next_step: str = "next_state"):
    # Определяем, это обработка callback или обычного сообщения
    if update.message is None and update.callback_query is not None:
        is_callback = True
        data = update.callback_query.data
        await update.callback_query.answer()
    else:
        is_callback = False
        data = update.message.text

    if is_callback is True:
        if data in Words.CANCEL.name or data in Words.NO.name:
            return await process_route(update, context, next_step="cancel")
    else:
        if data in _T_ALL(Words.CANCEL) or data in _T_ALL(Words.NO):
            return await process_route(update, context, next_step="cancel")

    try:
        route = context.user_data['route']
        current_state = context.user_data['current_state']
        try:
            try:
                state = route[current_state]
            except KeyError:
                str_err = f"В маршрутной карте отсутствует стадия '{current_state}'. Это ошибка разработчика."
                raise Exception(str_err)
            data_name = state['data_name']
        except KeyError:
            str_err = f"В маршруте '{route['name']}' в шаге '{current_state}' отсутствует наименование данных. " \
                      f"Проверьте наименование стадии маршрута или наличие поля 'data_name'"
            raise Exception(str_err)
        try:
            check_datatype = route[current_state]['check_datatype']
        except KeyError:
            check_datatype = ""

        if check_datatype != "":
            # Сохраняем полученные данные в контексте с проверкой типа
            try:
                if check_datatype == "int":
                    context.user_data[data_name] = int(data)
                elif check_datatype == "float":
                    context.user_data[data_name] = float(data)
                elif check_datatype == "datetime":
                    context.user_data[data_name] = parser.parse(update.message.text).replace(tzinfo=timezone.utc)
                    # context.user_data[data_name] = datetime.strptime(data, settings.DATETIME_FORMAT_TRADE)
                else:
                    raise Exception(f"В описании маршрута задан некорректный тип проверки данных: {check_datatype}")
            except ValueError:
                error_msg = "Некорректные данные. Повторите ввод."
                if is_callback:
                    await update.callback_query.edit_message_text(text=error_msg)
                else:
                    await update.message.reply_text(error_msg)
                return current_state
        else:
            # Сохраняем полученные данные в контексте без проверки типа
            context.user_data[data_name] = data

        return await process_route(update, context, next_step)
    except Exception as ex:
        if is_callback:
            await log_error_edit_message(ex, update.callback_query)
        else:
            await log_error_reply_message(ex, update)
        return ConversationHandler.END


async def process_route(update: Update,
                        context: CallbackContext,
                        next_step: str = "next_state",
                        next_step_message: str | Words = "",
                        send_message: bool = True):
    route = context.user_data['route']
    current_state = context.user_data['current_state']
    if update.message is None and update.callback_query is not None:
        is_callback = True
    else:
        is_callback = False
    try:
        next_state_handler_name = route[current_state][next_step]['handler_name']
        if send_message:
            msg = next_step_message if next_step_message != "" else route[current_state][next_step]['send_message']
            if type(msg) is Words:
                msg = translate(update, msg)
            # Сообщение передается только если оно есть. Если нет - не передаем.
            if msg != "":
                if route[current_state][next_step]['reply_markup_type'] == "const":
                    markup = route[current_state][next_step]['reply_markup_val']
                else:
                    code_to_exec = route[current_state][next_step]['reply_markup_val']

                    async def aexec(code, upd, ctx):
                        # Make an async function with the code and `exec` it
                        full_code = f'async def __ex(update, context): ' + ''.join(f'\n {lll}' for lll in code.split('\n'))
                        exec(full_code)
                        # Get `__ex` from local variables, call it and return the result
                        return await locals()['__ex'](upd, ctx)

                    markup = await aexec(code_to_exec, update, context)
                if is_callback:
                    # Обрабатываем callback.
                    # В маршруте Может быть передано 2 вида клавиатуры: Inline или Reply.
                    # Если Inline - просто заменяем клавиатуру в сообщении.
                    # Если Reply - убираем клавиатуру в сообщении и отправляем в чат сообщение с Reply клавиатурой
                    query = update.callback_query
                    # Если передана
                    if markup is None or isinstance(markup, InlineKeyboardMarkup):
                        await query.edit_message_text(text=msg, reply_markup=markup, parse_mode=ParseMode.HTML)
                    elif isinstance(markup, ReplyKeyboardMarkup):
                        await query.edit_message_reply_markup(reply_markup=None)
                        await context.bot.send_message(text=msg,
                                                       chat_id=update.effective_chat.id,
                                                       parse_mode=ParseMode.HTML,
                                                       reply_markup=markup)
                    else:
                        raise Exception(f"Передан неизвестный тип Markup: {type(markup)}")
                else:
                    # обрабатываем обычное сообщение
                    await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=markup)

        # Сохраняем в контексте следующий шаг как текущий, чтобы метод следующего шага мог это понять
        # Это важно в том случае, когда один и тот же метод может использоваться в разных шагах и в
        # зависимости от этого выполнять разные действия.
        context.user_data['current_state'] = next_state_handler_name
        if callable(next_state_handler_name):
            return await next_state_handler_name(update, context)
        else:
            return next_state_handler_name
    except Exception as ex:
        msg = route[current_state]['error']['send_message']
        next_state_handler_name = route[current_state]['error']['handler_name']
        if route[current_state]['error']['reply_markup_type'] == "const":
            markup = route[current_state]['error']['reply_markup_val']
        else:
            markup = eval(route[current_state]['error']['reply_markup_val'])
        if is_callback:
            # обрабатываем callback
            query = update.callback_query
            await log_error_edit_message(ex, query, msg)
            # await query.edit_message_text(text=msg, reply_markup=markup)
        else:
            await log_error_reply_message(ex, update, markup, msg)
        if callable(next_state_handler_name):
            return await next_state_handler_name(update, context)
        else:
            return next_state_handler_name


async def get_next_route_step(context: CallbackContext):
    route = context.user_data['route']
    current_state = context.user_data['current_state']
    return route[current_state]['next_state']['handler_name']


def get_user_lang_code(update: Update) -> str:
    user_id = update.effective_user.id
    lang_code = update.effective_user.language_code
    try:
        # Поиск кода пользователя в кэше
        save_lang_code = lang_codes[user_id]
        if lang_code is None or lang_code == "":
            lang_code = save_lang_code
        else:
            # если язык пользователя изменился - обновляем информацию в кэше
            if save_lang_code != lang_code:
                lang_codes[user_id] = lang_code
    except KeyError:
        # Данного пользователя не было в кэше - добавляем
        lang_codes[user_id] = lang_code

    return lang_code


def translate(update: Update, text_id: ids.Words | str) -> str:
    lang_code = get_user_lang_code(update)
    return langs.translate(text_id, lang_code)


# def translate_str(update: Update, text: str) -> str:
#     lang_code = get_user_lang_code(update)
#     return langs.translate(text, lang_code)
#
def get_all_translations(text: str | ids.Words) -> []:
    return langs.get_all_translations(text)

async def get_open_positions_coin_for_tg_user(tg_user_id: str) -> []:
    """
    Список тикеров монет, по которым у пользователя есть открытые позиции
    :param tg_user_id: id пользователя в телеграм (строка)
    :return: массив, каждый элемент массива - тикет монеты
    """
    report = []
    tg_user = await TelegramUser.objects.filter(telegram_id=tg_user_id).afirst()
    if tg_user is not None:
        deals = Deal.objects.select_related('coin_pair', 'coin_pair__coin_base', 'coin_pair__coin_quote')\
                            .filter(portfolio__user_id=tg_user.user_id, active=True)\
                            .order_by("coin_pair__coin_base__ticker", "coin_pair__coin_quote__ticker")
        async for deal in deals:
                if deal.coin_pair.symbol not in report:
                    if deal.sum_current > settings.MIN_POSITION_VOLUME:
                        report.append(deal.coin_pair.symbol)

    return report


async def check_user(update: Update) -> TelegramUser | None:
    """Проверяем авторизацию пользователя и наличие оплаты. При ошибке авторизации и окончании оплаченного периода -
    пишет в лог и отправляет пользователю соответствующее сообщение, после чего пробрасывает ошибку дальше."""
    try:
        return await security.auth_tg_user_async(update.effective_user.id)
    except security.NotAuthorized as ex:
        msg = f"{translate(update, Words.TG_USER)} {update.effective_user.name} {translate(update, Words.NOT_AUTHORIZED)}"
        logger.warning(msg)
        await update.message.reply_text(text=msg,
                                        reply_markup=keyboards.root_new_user.buttons(update))
        raise ex
    except security.PaymentRequired as ex:
        msg = f"{translate(update, Words.TG_USER)} {update.effective_user.name}: " \
              f"{translate(update, Words.PAYMENT_REQUIRED)}"
        logger.warning(msg)
        await update.message.reply_text(text=msg,
                                        reply_markup=keyboards.root_payment.buttons(update))
        raise ex


async def send_long_message(bot, chat_id, text, parse_mode, reply_markup):
    if chat_id != 0:
        if len(text) > 4096:
            for x in range(0, len(text), 4096):
                await bot.send_message(chat_id, text[x:x+4096], reply_markup=reply_markup)
        else:
            await bot.send_message(chat_id, text=text, parse_mode=parse_mode, reply_markup=reply_markup)


async def log_error_and_message(ex, update: Update, reply_markup=None, msg="Ошибка при обработке запроса"):
    if update.message is None and update.callback_query is not None:
        # is_callback = True
        query = update.callback_query
        return await log_error_edit_message(ex, query, msg)
    else:
        # is_callback = False
        return await log_error_reply_message(ex, update, reply_markup, msg)


async def log_error_edit_message(ex, query, msg="Ошибка при обработке запроса"):
    # stack = errors.full_stack()
    full_err = f"{msg}: {ex}"
    logger.error(full_err, exc_info=True)
    if settings.DEBUG:
        await query.edit_message_text(text=full_err)   # , parse_mode=ParseMode.HTML)
    else:
        await query.edit_message_text(text=msg)  # ,  parse_mode=ParseMode.HTML)


async def log_error_reply_message(ex, update, reply_markup=None, msg="Ошибка при обработке запроса"):
    full_err = f"{msg}: {ex}"
    logger.error(full_err, exc_info=True)
    if settings.DEBUG:
        if reply_markup is None:
            await update.message.reply_text(text=full_err)  # , parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(text=full_err, reply_markup=reply_markup)
    else:
        if reply_markup is None:
            await update.message.reply_text(text=msg)  # , parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(text=msg, reply_markup=reply_markup)


async def extract_chat_id(query):
    if query is not None and query.message is not None:
        return query.message.chat_id
    else:
        raise Exception("Из запроса не удалось извлечь chat_id")
