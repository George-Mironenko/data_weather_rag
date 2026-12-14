from asyncio import to_thread
import asyncio
import logging
from typing import Awaitable, Callable

from app.api.models import HistoryResponse, ErrorResponse, SuccessResponse
from app.services.sql_safety import is_safe_sql
from app.services.sql import clean_sql
from app.api.exceptions import (
    ModelResponseError,
    ModelUnavailableError,
    SqlExecutionError,
    NetworkError,
)
from app.services.llm import generate_sql
from app.utils.generate_promts import generate_retry_context
from app.db.duckdb_client import run_query

logger = logging.getLogger(__name__)

GenerateSqlFn = Callable[[str, str, str], Awaitable[str]]
RunQueryFn = Callable[[str], list[dict] | None]


async def run_sql_agent(
    request: str,
    prompt: str,
    max_retries: int = 3,
    generate_sql_fn: GenerateSqlFn = generate_sql,
    run_query_fn: RunQueryFn = run_query,
):
    attempts: list[HistoryResponse] = []
    attempts_str = ""

    for attempt in range(max_retries):
        now_attempt = attempt + 1
        logger.debug("Attempt number %s", now_attempt)

        if attempts:
            attempts_str = generate_retry_context(attempts)

        try:
            raw = await generate_sql_fn(prompt, request, attempts_str)
            logger.info("SQL Script is generated")

            sql = clean_sql(raw)
            logger.debug("SQL Script cleaned: %r", sql)

            if not is_safe_sql(sql):
                err = "Сгенерированный SQL не является безопасным (только SELECT/WITH)."
                attempts.append(HistoryResponse(count_attempt=now_attempt, sql=sql, error=err))
                logger.warning("SQL is not safe. New attempt")
                await asyncio.sleep(1)
                continue

            data = await to_thread(run_query_fn, sql)
            logger.info("SQL executed, rows=%s", len(data) if data is not None else 0)

            if not data:
                return SuccessResponse(
                    sql=sql,
                    data=[],
                    count_attempt=now_attempt,
                    message="Данные не найдены: запрос выполнен, но вернул 0 строк.",
                )
            return SuccessResponse(sql=sql, data=data)

        except ModelUnavailableError as e:
            logger.error("Model unavailable: %s", e)
            attempts.append(HistoryResponse(count_attempt=now_attempt, sql="", error=str(e)))
            await asyncio.sleep(2)
            continue

        except ModelResponseError as e:
            logger.warning("Model response error: %s", e)
            attempts.append(HistoryResponse(count_attempt=now_attempt, sql="", error=str(e)))
            await asyncio.sleep(1)
            continue

        except SqlExecutionError as e:
            logger.warning("SqlExecutionError: %s | sql=%s", e, e.original_sql)
            attempts.append(HistoryResponse(
                count_attempt=now_attempt,
                sql=e.original_sql,
                error=f"Ошибка выполнения SQL: {e}",
            ))
            await asyncio.sleep(1)
            continue

        except NetworkError as e:
            logger.error("NetworkError: %s", e)
            attempts.append(HistoryResponse(
                count_attempt=now_attempt,
                sql=e.original_sql,
                error=f"Сетевая ошибка: {e}",
            ))
            await asyncio.sleep(2)
            continue

        except Exception as e:
            logger.exception("Unknown error")
            return ErrorResponse(
                count_attempt=now_attempt,
                list_history=attempts,
                error=f"Неизвестная ошибка: {e}",
            )

    logger.error("After %s attempts, no valid SQL", max_retries)
    return ErrorResponse(
        count_attempt=max_retries,
        list_history=attempts,
        error=(
            "Не удалось выполнить запрос. "
            "Модель не смогла сгенерировать корректный SQL. "
            f"Попыток: {max_retries}."
        ),
    )


def _supports_message(cls) -> bool:
    return "message" in getattr(cls, "model_fields", {})