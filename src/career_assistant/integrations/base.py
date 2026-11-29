class SourceError(Exception):
    """Источник вакансий недоступен или вернул ошибку.

    Отличается от «ничего не найдено»: пользователю нужно сказать, что сервис
    временно не отвечает, а не что вакансий нет.
    """

    def __init__(self, message: str, *, code: str = "unavailable") -> None:
        super().__init__(message)
        self.code = code
