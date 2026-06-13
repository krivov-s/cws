from locales.ids import Words
from locales.vocabulary import map_id_to_lang


def translate(text: str | Words, lang_code: str = "en") -> str:
    try:
        if lang_code is None or lang_code == "":
            lang_code = "en"
        result = map_id_to_lang[text][lang_code]
    except KeyError:
        t = type(text)
        result = text.name if t is Words else text
    return result


def get_all_lang_codes(text: str | Words) -> []:
    try:
        dct = map_id_to_lang[text]
        return dct.keys()
    except KeyError:
        return []


def get_all_translations(data) -> []:           # str | Words | []
    try:
        result = []
        tdata = type(data)
        if tdata is str or tdata is Words:
            dct = map_id_to_lang[data]
            return dct.values()
        elif tdata is list:
            for d in data:
                result += get_all_translations(d)
        else:
            raise Exception(f"В переводчик передан неизвестный тип: {tdata}")
    except KeyError:
        return []

#
# def load_dictionary():
#     pass
#
#
# # При первичной загрузке модуля осуществляется чтение всех переводов и стрингов из текстового файла
# load_dictionary()
#
#
# def t_id(lang_code: str, text_id: Words) -> str:
#     try:
#         if lang_code == "":
#             lang_code = "en"
#         result = map_id_to_lang[text_id][lang_code]
#     except KeyError:
#         result = text_id.name
#     return result
#
#
# def t_str(lang_code: str, text: str) -> str:
#     try:
#         if lang_code == "":
#             lang_code = "en"
#         result = map_id_to_lang[text][lang_code]
#     except KeyError:
#         result = text
#     return result
#
