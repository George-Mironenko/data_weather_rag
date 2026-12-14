from fastapi import FastAPI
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
            "owned_by": "local"
        }]
    }

@app.post("/v1/chat/completions")
async def chat_completions(request: dict):
    messages = request.get("messages", [])
    user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

    result = await run_sql_agent(
        request=user_msg,
        max_retries=3,
        prompt=SYSTEM_PROMPT,
    )

    # result — SuccessResponse или ErrorResponse
    if getattr(result, "sql", None):
        content = f"SQL:\n{result.sql}\n\nДанные:\n{result.data}"
    elif getattr(result, "error", None):
        content = f"Ошибка: {result.error}"
    else:
        content = str(result)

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