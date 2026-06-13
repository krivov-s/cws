Порядок установки.

1. Установить python3.11 на debian
    https://techviewleo.com/how-to-install-python-3-on-debian/
    +   установить новую версию питона версией по-умолчанию
        sudo update-alternatives --install /usr/bin/python3 python3 /usr/local/bin/python3.11 1
2. Обновить pip
    python3 -m pip install --upgrade pip
3. Перейти в папку /srv и взять latest из svn
    svn checkout http://192.168.10.99/svn/crypto/trunk/cws
    3.1. Для последующих обновлений исходников - svn update
4. Создать виртуальное окружение python
    python3 -m venv ./venv
5. Установить пакет для mysql
    sudo apt-get install libmysqlclient-dev
6. Войти в виртуальное окружение и установить пакеты
    source ./venv/bin/activate
    pip install -r ./requirements.txt
7. Установить redis
    https://redis.io/docs/getting-started/installation/install-redis-on-linux/
8. Установить mysql
9. Создать базу cws
9.1. Запуск консоли mysql в docker: docker exec -it srv-mysql-1 mysql -u root -p
9.2. Команды внутри mysql
    create user 'cws'@'%' identified by 'cws';
    CREATE DATABASE cws DEFAULT CHARACTER SET utf8 DEFAULT COLLATE utf8_general_ci;
    GRANT ALL PRIVILEGES ON cws.* TO 'cws'@'%' WITH GRANT OPTION;
    !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
    !!! Чтобы тесты работали нужно пользователю cws выдать полные права, в т.ч. на создание и удаление БД !!!
    !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
10. Создать папку /var/log/cws. Выдать права пользователю cws
    chown -R cws:cws /var/log/cws
11. Выполнить миграцию и создание БД
    python3 manage.py makemigrations core
    python3 manage.py makemigrations tgbot
    python3 manage.py makemigrations trading
    python3 manage.py migrate
12. Выполнить тесты. Убедиться что все работает.
    source ./venv/bin/activate
    python3 manage.py test tests.test_trade_logic.TestTradeLogic
13. В redis разрешить запуск системы
    redis-cli
    SET sys_state run
14. Делаем сервис в debian
    cp linux_setup/cws.service /etc/systemd/system
    chmod 664 cws.service
    systemctl daemon-reload



