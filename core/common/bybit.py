import datetime
import pandas as pd
from core.common import bybit_http_mgr
from core.models import UserExchange


def create_exch_object(exchange: UserExchange):
    if exchange.name != 'bybit':
        raise Exception(f"Передана неподдерживаемая биржа: {exchange.name}")
    # if exchange.hostname != '':
    #     host = exchange.hostname

    bybit = bybit_http_mgr.BybitHttpManager()
    bybit.api_key = exchange.api_key
    bybit.api_secret = exchange.sec_key
    if exchange.hostname != '':
        bybit.endpoint = exchange.hostname
    else:
        bybit.endpoint = "https://api.bybit.com"

    return bybit


def load_spot_trades(exchange: UserExchange):
    session_spot = create_exch_object(exchange)
    # dt_since = datetime(2022,7,25,0,0,0,0)
    # ms_since = int(dt_since.timestamp())*1000
    # 1660825164464
    if exchange.last_sync_time != datetime.datetime.min:
        dt_start = exchange.last_sync_time
    else:
        dt_start = datetime.datetime.now() - datetime.timedelta(days=1)
    ms_start = int(dt_start.timestamp()) * 1000

    trades = session_spot.get_trades(category="spot", start_time=ms_start)
    if trades is not None:
        return trades['result']['list']
    else:
        return []


def get_instruments():
    session_spot = bybit_http_mgr.BybitHttpManager()
    instruments = session_spot.get_instruments(category="spot")
    if instruments is not None:
        return instruments['result']['list']
    else:
        return []


def get_quotes_history(symbol: str, interval: str, bars: int = 200) -> pd.DataFrame | None:  # , start: datetime, end: datetime) -> {}:
    """Возвращает {bars} баров заданного интервала (таймфрейма) в виде pandas dataframe.
    Данные отсортированы по возрастанию даты.
    Столбцы: 'DateTime', 'Open', 'High', 'Low', 'Close', 'Volume', 'Turnover'
    """
    if symbol == "":
        raise Exception("Не задан символ")
    if interval == "":
        raise Exception("Не задан интервал")

    # ms_start = int(start.timestamp()) * 1000
    # ms_end = int(end.timestamp()) * 1000
    session_spot = bybit_http_mgr.BybitHttpManager()
    result = session_spot.get_quotes_history(category="spot", symbol=symbol, interval=interval, limit=bars)
    if result is not None:
        if result['retMsg'] == 'OK':
            arr = result['result']['list']
            df = pd.DataFrame(arr, columns=['DateTime', 'Open', 'High', 'Low', 'Close', 'Volume', 'Turnover'])
            df['Open'] = pd.to_numeric(df['Open'])
            df['High'] = pd.to_numeric(df['High'])
            df['Low'] = pd.to_numeric(df['Low'])
            df['Close'] = pd.to_numeric(df['Close'])
            df['Volume'] = pd.to_numeric(df['Volume'])
            df['Turnover'] = pd.to_numeric(df['Turnover'])
            df['DateTime'] = df['DateTime'].apply(lambda t: datetime.datetime.utcfromtimestamp(int(t) / 1000))
            df = df.drop('Turnover', axis=1)
            # df = df.drop('Volume', axis=1)
            df = df.sort_values(by='DateTime')
            # df = df.set_index('DateTime')
            return df
        else:
            raise Exception(f"Ошибка при получении данных с биржи: {result['retMsg']}")
    else:
        return None
