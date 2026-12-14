class QueryError(Exception):
    pass

class SqlExecutionError(QueryError):
    def __init__(self, message: str, *, original_sql: str):
        super().__init__(message)
        self.original_sql = original_sql

class NetworkError(QueryError):
    def __init__(self, message: str, *, original_sql: str):
        super().__init__(message)
        self.original_sql = original_sql


class ModelUnavailableError(Exception):
    """Сеть/таймаут/5xx/429 — можно повторить."""

class ModelResponseError(Exception):
    """4xx/пустой ответ — повторять бессмысленно."""