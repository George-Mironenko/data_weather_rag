from asyncio import to_thread

from fastapi import FastAPI

from app.api.models import AskRequest, AskResponse, HistoryResponse
from app.services.sql_safety import is_safe_sql
from app.services.sql import clean_sql
from app.api.exceptions import SqlExecutionError
from app.services.llm import generate_sql
from app.utils.prompts import load_prompt
from app.utils.generate_promts import generate_retry_context
from app.db.duckdb_client import run_query


app = FastAPI(title="Weather Text-to-SQL API")

SYSTEM_PROMPT = (
    load_prompt("text2sql_system.txt")
    + "\n\nСхема данных:\n"
    + load_prompt("text2sql_schema.txt")
)

MAX_RETRIES = 3

@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, prompt=SYSTEM_PROMPT):
    attempts = []

    attempts_str = ''
    for attempt in range(MAX_RETRIES):
        if attempts:
            attempts_str = generate_retry_context(attempts)

        raw = await generate_sql(prompt, request.question,attempts_str)
        sql = clean_sql(raw)

        if not is_safe_sql(sql):
            attempts.append(
                HistoryResponse(
                    count_attempt=attempt,
                    sql=sql,
                    error="Сгенерированный SQL не является безопасным (только SELECT/WITH)."
                )
            )
        try:
            data = await to_thread(run_query, sql)
        except SqlExecutionError as e:
            attempts.append(
                HistoryResponse(
                    count_attempt=attempt,
                    sql=e.original_sql,
                    error=f"Ошибка выполнения SQL: {e}"
                )
            )
            continue
        except Exception as e:
            attempts.append(
                HistoryResponse(
                    count_attempt=attempt,
                    sql=sql,
                    error=f"Ошибка выполнения SQL: {e}"
                )
            )
            return AskResponse(sql=sql, data=[], error=f"Ошибка выполнения SQL: {e}")
    return AskResponse(sql=sql, data=data)

@app.get("/health")
def health():
    return {"ч  status": "ok"}