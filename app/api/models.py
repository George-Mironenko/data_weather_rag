from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=2000,
        description="Вопрос на естественном языке для генерации SQL",
        examples=["Какая максимальная температура была в Москве в январе 2024?"],
    )

class AskResponse(BaseModel):
    sql: str= Field(
        description="Сгенерированный SQL (None, если генерация не удалась)"
    )
    data: list[dict] = Field(
        description="Результат выполнения SQL"
    )

class ErrorResponse(BaseModel):
    sql: str = Field(
        default="Ошибка при генерации sql кода",
        description="Сгенерированный SQL (None, если генерация не удалась)"
    )
    error: str = Field(
        default="Ошибка сервера",
        description="Текст ошибки для пользователя"
    )

class HistoryResponse(BaseModel):
    count_attempt: int

    sql: str | None = Field(
        default=None,
        description="Сгенерированный SQL (None, если генерация не удалась)",
    )
    error: str | None = Field(
        default=None,
        description="Текст ошибки для пользователя",
    )
