from locales.ids import Words
from common_lib import errors
# from locales.langs import map_id_to_lang

map_id_to_lang = {
    errors.ask_admin: {
        'ru': 'Ошибка. Обратитесь к администратору',
        'en': 'Error. Please look for admin`s help'},
    Words.HELLO: {
        'ru': 'Здравствуйте',
        'en': 'Hi!'},
    Words.GREET_NEW_USER: {
        'ru': 'Здравствуйте, уважаемый пользователь!',
        'en': 'Hi, dear user!'},
    Words.ALREADY_REGISTERED: {
        'ru': 'вы уже зарегистрированы',
        'en': 'you are already registered'},
    Words.BYE: {
        'ru': 'До свидания!',
        'en': 'Bye!'},
    Words.DO_REGISTER: {
        'ru': 'Зарегистрироваться',
        'en': 'Register'},
    Words.REG_ENTER_NAME: {
        'en': 'Registration. Enter user name.',
        'ru': 'Регистрация. Введите имя пользователя.'},
    Words.REG_ENTER_PASS: {
        'en': 'Registration. Enter user password. Remember it, you will need it to access web-services in future',
        'ru': 'Введите пароль для доступа и запомните его, он потребуется в будущем для доступа к web-сервисам'},
    Words.PNL: {
        'en': 'PnL',
        'ru': 'PnL'},
    Words.REPORTS: {
        'ru': 'Отчеты',
        'en': 'Reports'},
    Words.MANAGE_POSITIONS: {
        'ru': 'Управление позициями',
        'en': 'Manage positions'},
    Words.MANAGE_DEPOSIT: {
        'ru': 'Управление депозитом',
        'en': 'Manage depo'},
    Words.SETTINGS: {
        'ru': 'Настройки',
        'en': 'Settings'},
    Words.POSITIONS: {
        'en': 'Positions',
        'ru': 'Позиции'},
    Words.REG_SUCCESS: {
        'en': 'Registration completed successfully.',
        'ru': 'Регистрация завершена успешно.'},
    Words.REG_INTERRUPT: {
        'en': 'Registration process interrupted.',
        'ru': 'Процесс регистрации прерван.'},
    Words.MENU_CHOICE: {
        'en': 'Select the desired item from the menu.',
        'ru': 'Выберите в меню нужный пункт.'},
    Words.MENU_RETURN: {
        'en': 'Return to the main menu.',
        'ru': 'Возврат в главное меню.'},
    Words.WHAT_DO: {
        'en': 'What should I do?',
        'ru': 'Что сделать?'},
    Words.CANCEL: {
        'en': 'Cancel',
        'ru': 'Отмена'},
    Words.ROUTE_ERROR: {
        'en': 'Route error: Name input should not be required during deletion!',
        'ru': 'Ошибка в маршруте: не должно быть ввод наименования при удалении!'},
    Words.DELETE_ERROR: {
        'en': 'Deletion is not possible: there are dependent objects.',
        'ru': 'Удаление невозможно: существуют зависимые объекты.'},
    Words.CHECK_DATA: {
        'en': 'Please check the entered data. Exchange:',
        'ru': 'Проверьте введенные данные. Биржа:'},
    Words.PASSWORD_NO: {
        'en': '. The password is not set. ',
        'ru': '. Пароль не установлен. '},
    Words.PASSWORD: {
        'en': '. Password. ',
        'ru': '. Пароль: '},
    Words.DEFAULT_PORTFOLIO: {
        'en': 'A default portfolio has been created. ',
        'ru': 'Создан портфель по-умолчанию. '},
    Words.IS_CORRECT: {
        'en': 'Is everything correct?',
        'ru': 'Все правильно?'},
    Words.NOT_CONFIRMED: {
        'en': 'Confirmation not received. The process has been canceled.',
        'ru': 'Подтверждение не получено. Процесс отменен.'},
    Words.SELECT_REPORT: {
        'en': 'Select report',
        'ru': 'Выберите отчет'},
    Words.CHOOSE_POSITION: {
        'en': 'Choose positions',
        'ru': 'Выберите позицию'},
    Words.DAY: {
        'en': 'Day',
        'ru': 'День'},
    Words.WEEK: {
        'en': 'Week',
        'ru': 'Неделя'},
    Words.MONTH: {
        'en': 'Month',
        'ru': 'Месяц'},
    Words.YEAR: {
        'en': 'Year',
        'ru': 'Год'},
    Words.DATES: {
        'en': 'Dates',
        'ru': 'Даты'},
    Words.TOTAL: {
        'en': 'Total',
        'ru': 'Всего'},
    Words.SET_COIN: {
        'en': 'Enter coin',
        'ru': 'Задать монету'},
    Words.ALL_COINS: {
        'en': 'All coins',
        'ru': 'Все монеты'},
    Words.PORTFOLIO: {
        'en': 'Portfolio',
        'ru': 'Портфель'},
    Words.COIN: {
        'en': 'Coin',
        'ru': 'Монета'},
    Words.PAYMENT_REQUIRED: {
        'en': "You've got no money. Go pay or eat shit.",
        'ru': 'Оплаченный период завершен. Для получения доступа необходима оплата, свяжитесь с администратором.'},
    Words.DO_PAYMENT:{
        'en': 'Payment info',
        'ru': 'Сведения по оплате'},
    Words.TG_USER:{
        'en': 'Telegram user',
        'ru': 'Пользователь телеграм'},
    Words.NO: {
        'en': 'No',
        'ru': 'Нет'},
    Words.YES: {
        'en': 'Yes',
        'ru': 'Да'},
    # Words.EXCHANGE: {
    #     'en': '',
    #     'ru': ''},
    ###### NEW ######
    Words.EXCHANGES: {
        'en': 'Exchanges',
        'ru': 'Биржи'},
    Words.PORTFOLIOS: {
        'en': 'Portfolios',
        'ru': 'Портфели'},
    Words.LOAD_TRADES: {
        'en': 'Upload trades',
        'ru': 'Загрузить сделки'},
    Words.REPORT_CONFIG: {
        'en': 'Configuration report',
        'ru': 'Отчет о конфигурации'},
    Words.ROOT_MENU: {
        'en': 'Main menu',
        'ru': 'Главное меню'},
    Words.ADD: {
        'en': 'Create',
        'ru': 'Создать'},
    Words.MOD: {
        'en': 'Change',
        'ru': 'Изменить'},
    Words.DEL: {
        'en': 'Delete',
        'ru': 'Удалить'},
    Words.CHOOSE_EXCHANGE: {
        'en': 'Select the exchange',
        'ru': 'Выберите биржу'},
    Words.APIKEY: {
        'en': 'Enter api-key',
        'ru': 'Введите api ключ'},
    Words.SECKEY: {
        'en': 'Enter security-key',
        'ru': 'Введите секретный ключ'},
    Words.EXCH_ENTER_PASSWORD: {
        'en': "Please enter the password for the key. If there is no password, enter '-'",
        'ru': "Введите пароль для ключа. Если пароль отсутствует - введите знак '-'"},
    Words.CHOOSE_DEFAULT_PORTFOLIO: {
        'en': "Select the default portfolio for the created exchange",
        'ru': "Выберите портфель по-умолчанию для создаваемой биржи"},
    Words.ENTER_CONFIRM_REG_KEYS: {
        'en': "The message about the automatic creation of the portfolio should be generated dynamically.",
        'ru': "Сообщение об автоматическом создании портфеля должно быть создано динамически"},
    Words.EXCH_CREATE_ERROR: {
        'en': "Error creating exchange for the user.",
        'ru': "Ошибка создания биржи для пользователя."},
    Words.EXCH_CREATE_SUCCESS: {
        'en': "A new exchange has been created.",
        'ru': "Новая биржа создана."},
    Words.EXCH_MOD_CHOOSE: {
        'en': "Please select the exchange to edit.",
        'ru': "Выберите биржу для редактирования."},
    Words.EXCH_DEL_SUCCES: {
        'en': "The exchange has been deleted.",
        'ru': "Биржа удалена."},
    Words.EXCH_DEL_SURE: {
        'en': "Are you sure you want to delete the selected exchange?",
        'ru': "Вы уверены что хотите удалить выбраннeую биржу?"},
    Words.LOAD_TRADES_FORMAT: {
        'en': "Are you sure you want to delete the selected exchange?",
        'ru': "Выберите формат загрузки."},
    Words.PORT_CREATE_NEW: {
        'en': "Please enter the name of the new portfolio.",
        'ru': "Введите наименование нового портфеля."},
    Words.PORT_CREATE_SUCCESS: {
        'en': "The portfolio has been created.",
        'ru': "Портфель создан."},
    Words.PORT_MOD_CHOOSE: {
        'en': "Please select the portfolio to edit.",
        'ru': "Выберите портфель для редактирования"},
    Words.PORT_MOD_NEW: {
        'en': "Please enter the new name for the portfolio.",
        'ru': "Введите новое имя портфеля"},
    Words.PORT_MOD_SUCCESS: {
        'en': "The portfolio has been edited.",
        'ru': "Портфель отредактирован"},
    Words.PORT_DEL_CHOOSE: {
        'en': "Select the portfolio to delete.",
        'ru': "Выберите портфель для удаления"},
    Words.PORT_DEL_SURE: {
        'en': "Are you sure you want to delete the selected portfolio?",
        'ru': "Вы уверены что хотите удалить выбранный портфель?"},
    Words.PORT_DEL_SUCCESS: {
        'en': "The portfolio has been deleted.",
        'ru': "Портфель удален."},
    Words.FILE_FORMAT_GENERAL: {
        'en': "Universal, csv.",
        'ru': "Универсальный, csv."},
    Words.FILE_FORMAT_BYBIT: {
        'en': "Bybit trades, xlsx.",
        'ru': "Bybit trades, xlsx."},
    Words.DOWNLOAD_CANCEL: {
        'en': "Upload canceled.",
        'ru': "Загрузка отменена."},
    Words.DOWNLOAD_CHOOSE: {
        'en': "Select and upload the file.",
        'ru': "Выберите и загрузите файл."},
    Words.DOWNLOAD_START: {
        'en': "Are we starting the processing of the uploaded file?",
        'ru': "Начинаем обработку загруженного файла?"},
    Words.DOWNLOAD_COMPLETE: {
        'en': "Upload completed.",
        'ru': "Загрузка завершена"},
    Words.DOWNLOAD_NOT_AUTH: {
        'en': "Confirmation not received. The process has been canceled.",
        'ru': "Подтверждение не получено. Процесс отменен."},
    Words.DOWNLOAD_ERROR: {
        'en': "Data upload error.",
        'ru': "Ошибка загрузки данных."},
    Words.FILE_FORMAT_INSTRUCTIONS: {
        'en': "<b>Selected file upload format: delimited text file</b>\n"
              "Fields in the file: Date; Pair; Direction; Price; Volume; Fees; TradeId; OrderId.\n"
              " - <b>Date</b> - UTC date/time of the trade, format: YYYY-MM-DD HH:MM:SS. <b>The format must be strictly adhered to! Uploading will be interrupted if there is a mismatch!</b>\n"
              " - <b>Pair</b> - trading pair (e.g., BTC/USDT)\n"
              " - <b>Direction</b> - buy/sell/Покупка/Продажа/deposit/withdrawal/пополнение/вывод\n"
              " - <b>Price</b> - buy/sell price (not specified for deposit/withdrawal), <b>decimal separator is a dot</b>!\n"
              " - <b>Volume</b> - trade volume (number of base coins)/deposit/withdrawal\n"
              " - <b>Fees</b> - coin and fee amount (e.g., 0.000088360BTC). (not specified for deposit/withdrawal)\n"
              " - <b>TradeId</b> - trade ID, if absent, it will be generated automatically\n"
              " - <b>OrderId</b> - order ID, an order can have multiple trades, if absent, it is equated to the trade\n"
              " - <b>Portfolio</b> - name of the portfolio in which the trades will be conducted, if absent, the default portfolio for the selected exchange will be used. If the name is specified but not found in the database, a portfolio with that name will be created.\n"
              " - <b>Exchange</b> - name of the exchange where the trade took place. If an exchange with that name does not exist, it will be created.\n"
              " The number of columns in the header (essentially, the number of delimiters) must strictly match the number of columns with data.\n",
        'ru': "<b>Выбран общий формат загрузки - текстовый файл с разделителем</b>\n" 
              "Поля в файле: Date; Pair; Direction; Price; Volume; Fees; TradeId; OrderId:.\n" 
              "  - <b>Date</b> - дата/время совершения сделки в UTC, формат: YYYY-MM-DD HH:MM:SS. " 
              "<b>Формат должен строго совпадать! При несовпадении загрузка будет прервана!</b>\n" 
              "  - <b>Pair</b> - торговая пара (например: BTC/USDT)\n" 
              "  - <b>Direction</b> - buy/sell/Покупка/Продажа/deposit/withdrawal/пополнение/вывод\n" 
              "  - <b>Price</b> - цена покупки/продажи (для пополнения/вывода - не указывается), " 
              "<b>здесь и далее в цифрах десятичный знак - точка</b>!\n" 
              "  - <b>Volume</b> - объем сделки (кол-во базовых монет)/пополнения/вывода\n" 
              "  - <b>Fees</b> - монета и размер комиссии (например - 0.000088360BTC). " 
              "(для пополнения/вывода - не указывается)\n" 
              "  - <b>TradeId</b> - id трейда, если отсутствует - будет сформирован автоматически\n" 
              "  - <b>OrderId</b> - id ордера, в ордере может быть несколько трейдов, " 
              "если отсутствует - приравнивается трейду\n" 
              "  - <b>Portfolio</b> - наименование портфеля, в котором будут проводиться сделки, " 
              "если отсутствует - берется портфель по-умолчанию для выбранной биржи. Если название указано, " 
              "но не найдено в базе данных - портфель с тамим названием будет создан.\n" 
              "  - <b>Exchange</b> - наименованеи биржи, на которой был совершен трейд. Если биржа с таким " 
              "именем отсутствует - она будет создана.\n " 
              "  Количество колонок в заголовке (по сути - количество разделителей) должно строго равняться количеству колонок с данными.\n"},
    Words.FILE_FORMAT_TYPE: {
        'en': "Format - ",
        'ru': "Формат - "},
    Words.FILE_DOWNLOAD: {
        'en': "File upload in progress. ",
        'ru': "Загрузка файла. "},
    Words.FILE_FORMAT_INSTRUCTIONS_BYBIT: {
        'en': "You have selected a file in ByBit exchange format - an Excel file that is exported from the ByBit website, " 
              "specifically from the Order History (transactionRecord) section.",
        'ru': "Выбран файл формата биржи ByBit - файл excel, который выгружается с сайта Bybit, "
              "из раздела истории ордеров (transactionRecord)."},
    Words.FILE_FORMAT_ERROR: {
        'en': "I apologize for the confusion. Please choose one of the provided file formats.",
        'ru': "Задан некорректный формат файла. Выберите один из предложенных."},
    Words.REGKEYS_START: {
        'en': "Registering API keys for the exchange ",
        'ru': "Регистрация ключей для биржи "},
    Words.REGKEYS_END: {
        'en': " has been successfully completed.",
        'ru': " успешно завершена."},
    Words.REGKEYS_REPLACE: {
        'en': "Replacing API keys for the exchange ",
        'ru': "Замена ключей для биржи "},
    Words.REGKEYS_ACTIVE: {
        'en': " The trade survey has been activated.",
        'ru': " Опрос сделок активирован."},
    Words.REGKEYS_NO_ACTIVE: {
        'en': " The trade survey has not been activated because valid API key and Secret key are not provided.",
        'ru': " Опрос сделок не активирован, поскольку не заданы корректные Api key и Secret key."},
    Words.LOAD_TRADES_WORKING: {
        'en': "The trade loading is in progress.",
        'ru': "Осуществляется загрузка сделок"},
    Words.LOAD_TRADES_READY: {
        'en': "The file upload of trades has been successfully completed.",
        'ru': "Загрузка файла с трейдами успешно завершена."},
    Words.LOAD_TRADES_UNKNOWN: {
        'en': "Unknown file format!",
        'ru': "Неизвестный формат файла!"},
    Words.PROCESS_STOP: {
        'en': "The process has been interrupted.",
        'ru': "Процесс прерван."},
    Words.BASE_PORTFOLIO: {
        'en': "Base",
        'ru': "Базовый"},
    Words.TELEGRAM: {
        'en': "Telegram: ",
        'ru': "Телеграм: "},
    Words.REPORT_DEALS: {
        'en': 'Deals',
        'ru': 'Сделки'},
    Words.REPORT_DEPO: {
        'en': 'Depo',
        'ru': 'Депозит'},
    Words.CHOOSE_INTERVAL: {
        'en': 'Choose interval',
        'ru': 'Выберите интервал'},
    Words.CHOOSE_COIN: {
        'en': 'Choose coin',
        'ru': 'Выберите монету'},
    Words.ENTER_DATE_BEGIN: {
        'en': 'Enter date begin',
        'ru': 'Введите дату начала'},
    Words.ENTER_DATE_END: {
        'en': 'Enter date end',
        'ru': 'Введите дату окончания'},
}
