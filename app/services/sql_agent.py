from typing import Awaitable, Callable, Any
from asyncio import to_thread
import logging

from app.api.models import HistoryResponse, ErrorResponse, SuccessResponse
from app.services.sql_safety import is_safe_sql
from app.services.sql import clean_sql
from app.api.exceptions import ModelResponseError, ModelUnavailableError
from app.api.exceptions import SqlExecutionError, NetworkError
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
        run_query_fn: RunQueryFn = run_query
):
    attempts: list[HistoryResponse] = []

    attempts_str = ''
    for attempt in range(max_retries):
        now_attempt = attempt + 1
        logger.debug(f"Attempt number {now_attempt}")

        if attempts:
            attempts_str = generate_retry_context(attempts)

        try:
            raw = await generate_sql_fn(prompt, request, attempts_str)
            logger.info("SQL Script is generated")

            sql = clean_sql(raw)
            logger.debug("SQL Script has been cleaned")

            if not is_safe_sql(sql):
                attempts.append(HistoryResponse(
                    count_attempt=now_attempt,
                    sql=sql,
                    error="Сгенерированный SQL не является безопасным (только SELECT/WITH)."
                ))
                logger.warning("SQL is not safe. New attempt")
                continue

            data = await to_thread(run_query_fn, sql)
            logger.info("Generate SQL script is success")
            return SuccessResponse(sql=sql, data=data)

        except ModelUnavailableError as e:
            logger.error("Model unavailable: %s", e)
            attempts.append(HistoryResponse(
                count_attempt=now_attempt, sql="", error=str(e)
            ))
            continue

        except ModelResponseError as e:
            logger.warning("Model response error: %s", e)
            attempts.append(HistoryResponse(
                count_attempt=now_attempt, sql="", error=str(e)
            ))
            continue

        except SqlExecutionError as e:
            attempts.append(HistoryResponse(
                count_attempt=now_attempt,
                sql=e.original_sql,
                error=f"Ошибка выполнения SQL: {e}"
            ))
            logger.warning("SqlExecutionError, new attempt: %s", e)
            continue

        except NetworkError as e:
            logger.error("NetworkError: %s", e)
            return ErrorResponse(
                count_attempt=now_attempt,
                list_history=attempts,
                error=f"Сетевая ошибка: {e}"
            )

        except Exception as e:
            logger.exception("Unknown error")
            return ErrorResponse(
                count_attempt=now_attempt,
                error=f"Ошибка выполнения: {e}",
                list_history=attempts
            )

    return ErrorResponse(
        count_attempt=max_retries,
        list_history=attempts,
        error="Не удалось выполнить запрос: модель не смогла сгенерировать корректный SQL"
    )
