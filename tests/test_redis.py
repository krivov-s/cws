# from django.test import TestCase
from django.test import SimpleTestCase
# from django.conf import settings
# from core.redis import server as redis_server
from core.redis.redis_global import server as redis_server
import json
import time


class TestRedis(SimpleTestCase):
    def setUp(self):
        # Установки запускаются перед каждым тестом
        # self.bybit.apikey = self.exchange_keys['bybit']['api_key']
        # self.bybit.secret = self.exchange_keys['bybit']['secret_key']
        pass

    def tearDown(self):
        # Очистка после каждого метода
        pass

    # def test_getset(self):
    #     redis_server.lpush('q1', 'msg1')
    #     redis_server.lpush('q1', 'msg2')
    #     redis_server.lpush('q1', 'msg3')
    #     request = {'coin': 'BTC', 'tg_user_id': 12345, 'tg_chat_id': 12345}
    #     redis_server.lpush('q1', json.dumps(request))
    #
    #     msg = redis_server.brpop('q1')
    #     print(msg[0].decode(), msg[1].decode())
    #     print(redis_server.brpop('q1'))
    #     print(redis_server.brpop('q1'))
    #     print(json.loads(redis_server.brpop('q1')[1]))
    #
    #     redis_server.set('test_str', 'val1')
    #     redis_server.set('test_str', 'val2')
    #     print(redis_server.get('test_str').decode())
    #     print(redis_server.get('test_str').decode())
    #
    #     redis_server.set('test_int', 12)
    #
    #     test_val = "BTC"
    #     test_val_json = json.dumps(test_val)
    #     redis_server.set('coin', test_val_json)
    #
    #     message = {'user_id': '2548965', 'user_name': 'svk', 'message': 'Это тестовое сообщение'}
    #     s_msg = json.dumps(message)
    #     redis_server.set('test_json', s_msg)
    #     redis_server.hmset('test_hmap', message)
    #
    #     print(redis_server.get('test_str').decode())
    #     print(redis_server.get('test_int').decode())
    #
    #     test_val_json = redis_server.get('coin')
    #     test_val = json.loads(test_val_json)
    #     print(test_val)
    #
    #     s_msg = redis_server.get('test_json')
    #     o_msg = json.loads(s_msg)
    #     print(o_msg)
    #
    #     o_msg = redis_server.hgetall('test_hmap')
    #     print(o_msg)
    #     print(o_msg[b"user_name"])
    #     print(o_msg[b"user_name"].decode())
    #
    #     arr_str_encoded = [str(y).encode('utf8') for y in range(10000)]
    #     arr_str_json = [json.dumps(str(y)) for y in range(10000)]
    #     start = time.time()
    #     for i in range(10000):
    #         s = arr_str_encoded[i].decode()
    #         s1 = s
    #     stop = time.time()
    #     print(f"pure string decode: {stop-start} ms.")
    #
    #     start = time.time()
    #     for i in range(10000):
    #         s = json.loads(arr_str_json[i])
    #         s1 = s
    #     stop = time.time()
    #     print(f"string with json: {stop-start} ms.")
