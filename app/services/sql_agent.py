from asyncio import to_thread

from app.api.models import HistoryResponse, ErrorResponse, SuccessResponse
from app.services.sql_safety import is_safe_sql
from app.services.sql import clean_sql
from app.api.exceptions import SqlExecutionError, NetworkError
from app.services.llm import generate_sql
from app.utils.generate_promts import generate_retry_context
from app.db.duckdb_client import run_query


async def run_sql_agent(
        request: str,
        prompt: str,
        max_retries: int = 3
):
    attempts: list[HistoryResponse] = []

    attempts_str = ''
    for attempt in range(max_retries):
        if attempts:
            attempts_str = generate_retry_context(attempts)

        raw = await generate_sql(prompt, request,attempts_str)
        sql = clean_sql(raw)

        if not is_safe_sql(sql):
            attempts.append(
                HistoryResponse(
                    count_attempt=attempt + 1,
                    sql=sql,
                    error="Сгенерированный SQL не является безопасным (только SELECT/WITH)."
                )
            )
            continue
        try:
            data = await to_thread(run_query, sql)

            return SuccessResponse(sql=sql, data=data)
        except SqlExecutionError as e:
            attempts.append(
                HistoryResponse(
                    count_attempt=attempt + 1,
                    sql=e.original_sql,
                    error=f"Ошибка выполнения SQL: {e}"
                )
            )
            continue
        except NetworkError as e:
            # TODO: До делать обработку сетевых ошибок если проблема то мы ждем ещё раз запускаем
            return ErrorResponse(error=f"Сетевая ошибка: {e}")
        except Exception as e:
            return ErrorResponse(error=f"Ошибка выполнения SQL: {e}")

    return ErrorResponse(
        error="Ошибка выполнение программы. Извините что не смогли выполнить запрос"
    )
