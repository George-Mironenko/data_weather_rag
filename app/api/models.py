from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=2000,
        description="Вопрос на естественном языке для генерации SQL",
        examples=["Какая максимальная температура была в Москве в январе 2024?"],
    )

class HistoryResponse(BaseModel):
    count_attempt: int = Field(
        description="Количество попыток для генерации"
    )

    sql: str | None = Field(
        default=None,
        description="Сгенерированный SQL (None, если генерация не удалась)",
    )
    error: str | None = Field(
        default=None,
        description="Текст ошибки для пользователя",
    )

class AskResponse(BaseModel):
    sql: str= Field(
        default="Ошибка сервера",
        description="Сгенерированный SQL (None, если генерация не удалась)"
    )
    count_attempt: int = Field(
        default=-1,
        description="Количество попыток для генерации"
    )
    list_history: list[HistoryResponse] = Field(
        default=None,
        description="История ошибок."
    )


class SuccessResponse(AskResponse):
    data: list[dict] = Field(
        description="Результат выполнения SQL"
    )

class ErrorResponse(AskResponse):
    error: str = Field(
        default="Ошибка сервера",
        description="Текст ошибки для пользователя"
    )


