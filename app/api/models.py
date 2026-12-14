from pydantic import BaseModel, Field
from typing import Any


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=2000,
        description="Вопрос на естественном языке для генерации SQL",
        examples=["Какая максимальная температура была в Москве в январе 2024?"],
    )


class HistoryResponse(BaseModel):
    count_attempt: int = Field(
        default=0,
        description="Номер попытки",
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
    sql: str = Field(
        default="Ошибка сервера",
        description="Сгенерированный SQL",
    )
    count_attempt: int = Field(
        default=-1,
        description="Количество попыток для генерации",
    )
    list_history: list[HistoryResponse] = Field(
        default_factory=list,
        description="История ошибок",
    )


class SuccessResponse(AskResponse):
    data: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Результат выполнения SQL",
    )
    message: str | None = Field(
        default=None,
        description="Пояснение (например, 'данных нет')",
    )


class ErrorResponse(AskResponse):
    error: str = Field(
        default="Ошибка сервера",
        description="Текст ошибки для пользователя",
    )