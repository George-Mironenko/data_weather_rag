from fastapi import FastAPI

from app.api.models import AskRequest, AskResponse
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

@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest):
    return await run_sql_agent(
        request=request.question,
        max_retries=3,
        prompt=SYSTEM_PROMPT,
    )

@app.get("/health")
def health():
    return {"ч  status": "ok"}