from ..integrations.base import SourceError
from .i18n import tr


def source_error_text(error: SourceError) -> str:
    messages = {
        "hh_agent": ("hh.ru отклонил HH_USER_AGENT. Проверь контактный адрес.",
                     "hh.ru rejected HH_USER_AGENT. Check the contact address."),
        "hh_token": ("hh.ru отклонил токен. Проверь HH_TOKEN.",
                     "hh.ru rejected the token. Check HH_TOKEN."),
        "hh_access": ("hh.ru запретил запрос. Проверь права приложения и HH_TOKEN.",
                      "hh.ru denied access. Check the app permissions and HH_TOKEN."),
        "network": ("Не удалось подключиться к API. Проверь сеть или повтори позже.",
                    "Could not reach the API. Check your connection or try again later."),
        "http": ("API вернул ошибку. Попробуй позже.", "The API returned an error. Try again later."),
        "response": ("API вернул неожиданный ответ.", "The API returned an unexpected response."),
    }
    return tr(*messages.get(error.code, ("Источник недоступен.", "This source is unavailable.")))
