class QueryError(Exception):
    pass

class SqlExecutionError(QueryError):
    def __init__(self, message: str, *, original_sql: str):
        super().__init__(message)
        self.original_sql = original_sql

class NetworkError(QueryError):
    # TODO: сделать класс для обработки ошибки при сети. И сделать так, что бы программа ждала какое-то время
    pass


class ModelUnavailableError(Exception):
    """Сеть/таймаут/5xx/429 — можно повторить."""

class ModelResponseError(Exception):
    """4xx/пустой ответ — повторять бессмысленно."""