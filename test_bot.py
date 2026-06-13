import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Updater, CommandHandler, CallbackQueryHandler, Application

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)
logger = logging.getLogger(__name__)


async def start(update, _):
    keyboard = [
        [
            InlineKeyboardButton("Option 1", callback_data='go back'),
            InlineKeyboardButton("Option 2", callback_data='топай вперед'),
        ],
        [InlineKeyboardButton("Option 3", callback_data='вали')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    # для версии 20.x необходимо использовать оператор await
    await update.message.reply_text('Пожалуйста, выберите:', reply_markup=reply_markup)


async def button(update, _):
    query = update.callback_query
    variant = query.data

    # `CallbackQueries` требует ответа, даже если
    # уведомление для пользователя не требуется, в противном
    #  случае у некоторых клиентов могут возникнуть проблемы.
    # смотри https://core.telegram.org/bots/api#callbackquery.
    # для версии 20.x необходимо использовать оператор await
    await query.answer(text=f"Выбранный вариант: {variant}")

    # редактируем сообщение, тем самым кнопки
    # в чате заменятся на этот ответ.
    # для версии 20.x необходимо использовать оператор await
    # await query.edit_message_text(text=f"Выбранный вариант: {variant}")

async def help_command(update, _):
    # для версии 20.x необходимо использовать оператор await
    await update.message.reply_text("Используйте `/start` для тестирования.")


if __name__ == '__main__':
    # для версии 20.x необходимо создать только 1 объект
    # приложение через `Application.builder()`
    app = Application.builder().token("5847353059:AAGBEPXG-6gaFqa0mDlLxBZuQ_DMD5Jf4Os").build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(CommandHandler('help', help_command))

    # Запуск бота в версии 20.x
    app.run_polling()
