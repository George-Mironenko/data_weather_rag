import time

from fastapi import FastAPI

from app.core.metrics import record_request, timed
from app.api.models import AskRequest, AskResponse, SuccessResponse, ErrorResponse
from app.services.sql_agent import run_sql_agent
from app.utils.prompts import load_prompt
from app.core.logging import setup_logging

setup_logging()

app = FastAPI(title="Weather Text-to-SQL API")

SYSTEM_PROMPT = (
    load_prompt("text2sql_system.txt")
    + "\n\nСхема данных:\n"
    + load_prompt("text2sql_schema.txt")
)


@app.get("/v1/models")
async def list_models():
    return {
        "object": "list",
        "data": [{
            "id": "weather-sql-agent",
            "object": "model",
            "created": 0,
            "owned_by": "local",
        }],
    }


@app.post("/v1/chat/completions")
async def chat_completions(request: dict):
    messages = request.get("messages", [])
    user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

    if "Generate a concise title" in user_msg or "summarizing the chat history" in user_msg:
        return _openai_response('{"title": "Погода"}')

    start = time.perf_counter()
    result = await run_sql_agent(request=user_msg, max_retries=3, prompt=SYSTEM_PROMPT)
    latency_ms = int((time.perf_counter() - start) * 1000)

    if isinstance(result, SuccessResponse):
        if result.data:
            content = f"SQL:\n{result.sql}\n\nДанные ({len(result.data)} строк):\n{result.data}"
            record_request(
                question=user_msg, status="success",
                sql=result.sql, rows=len(result.data),
                count_attempt=result.count_attempt,
                latency_ms=latency_ms,
            )
        else:
            content = f"SQL:\n{result.sql}\n\nДанные не найдены: запрос выполнен, но вернул 0 строк."
            record_request(
                question=user_msg, status="empty",
                sql=result.sql, rows=0,
                count_attempt=result.count_attempt,
                latency_ms=latency_ms,
            )
    elif isinstance(result, ErrorResponse):
        content = f"Ошибка: {result.error}"
        if result.list_history:
            content += "\n\nПопытки:\n" + "\n".join(
                f"- #{h.count_attempt}: {h.error}" for h in result.list_history
            )
        record_request(
            question=user_msg, status="error",
            error_type=_classify_error(result.error),
            error_message=result.error,
            count_attempt=result.count_attempt,
            latency_ms=latency_ms,
        )
    else:
        content = str(result)
        record_request(question=user_msg, status="error",
                       error_type="unknown", error_message=str(result),
                       latency_ms=latency_ms)

    return _openai_response(content)


def _classify_error(msg: str) -> str:
    m = msg.lower()
    if "провайдер" in m or "модель" in m or "таймаут" in m:
        return "model"
    if "sql" in m or "синтаксис" in m or "безопасн" in m:
        return "sql_execution"
    if "s3" in m or "сеть" in m or "network" in m:
        return "network"
    return "unknown"


def _openai_response(content: str) -> dict:
    return {
        "id": "chatcmpl-xxx",
        "object": "chat.completion",
        "created": 0,
        "model": "weather-sql-agent",
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": content},
            "finish_reason": "stop",
        }],
    }


@app.get("/health")
def health():
    return {"status": "ok"}



@app.get("/metrics/summary")
def metrics_summary():
    import sqlite3
    with sqlite3.connect("logs/metrics.db") as con:
        con.row_factory = sqlite3.Row
        total = con.execute("SELECT COUNT(*) c FROM requests").fetchone()["c"]
        by_status = {
            r["status"]: r["c"]
            for r in con.execute("SELECT status, COUNT(*) c FROM requests GROUP BY status")
        }
        by_error = {
            r["error_type"]: r["c"]
            for r in con.execute(
                "SELECT error_type, COUNT(*) c FROM requests WHERE status='error' GROUP BY error_type"
            )
        }
        avg_latency = con.execute("SELECT AVG(latency_ms) a FROM requests").fetchone()["a"]
        avg_attempts = con.execute("SELECT AVG(count_attempt) a FROM requests").fetchone()["a"]
    return {
        "total": total,
        "by_status": by_status,
        "by_error_type": by_error,
        "avg_latency_ms": round(avg_latency or 0, 1),
        "avg_attempts": round(avg_attempts or 0, 2),
    }