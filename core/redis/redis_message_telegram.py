import json


class RMessageTelegram(object):
    """
    Экземпляры этого класса используются при передаче сообщений пользователю в Телеграм
    """
    def __init__(self):
        self.tg_user_name = ""
        self.tg_user_id = ""
        self.tg_chat_id = ""
        self.message = ""
        self.file_path = ""
        self.file_name = ""

    def __str__(self):
        return f"Message to telegram for user {self.tg_user_name} "

    def get_dct(self) -> {}:
        return {
            'tg_user_name': self.tg_user_name,
            'tg_user_id': self.tg_user_id,
            'tg_chat_id': self.tg_chat_id,
            'message': self.message,
            'file_path': self.file_path,
            'file_name': self.file_name
        }

    def get_json(self) -> str:
        return json.dumps(self.get_dct(), ensure_ascii=False)

    def load_from_json(self, str_json) -> None:
        json_obj = json.loads(str_json)
        self.tg_user_name = json_obj['tg_user_name']
        self.tg_user_id = json_obj['tg_user_id']
        self.tg_chat_id = json_obj['tg_chat_id']
        self.message = json_obj['message']
        self.file_path = json_obj['file_path']
        self.file_name = json_obj['file_name']
