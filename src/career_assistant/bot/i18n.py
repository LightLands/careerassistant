"""Language context for a Telegram update or a subscription notification."""
from contextlib import contextmanager
from contextvars import ContextVar

_language = ContextVar("language", default="ru")


@contextmanager
def use_language(language: str):
    token = _language.set(language)
    try:
        yield
    finally:
        _language.reset(token)


def tr(russian: str, english: str) -> str:
    return english if _language.get() == "en" else russian
