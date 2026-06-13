from django.db import transaction
# from django.conf import settings
# from core.common.classes import Order
# from django.contrib.auth.models import User
# from core.models import UserExchange

import logging
logger = logging.getLogger(__name__)


def save_array_to_db(arr_objects: [], start_transaction: bool = True) -> None:
    if len(arr_objects) > 0:
        # Запись в БД выполняем в транзакции
        if start_transaction is True:
            with transaction.atomic():
                for obj in arr_objects:
                    obj.save()
        else:
            for obj in arr_objects:
                obj.save()

