from os import getenv
import logging

from openai import AsyncOpenAI, APIConnectionError, APITimeoutError, APIStatusError
from app.api.exceptions import ModelUnavailableError, ModelResponseError

logger = logging.getLogger(__name__)

aclient = AsyncOpenAI(
    base_url=getenv("MODEL_BASE_URL", "https://api.groq.com/openai/v1"),
    api_key=getenv("API_MODEL"),
    timeout=60.0,
    max_retries=1,
)

MODEL_NAME = getenv("MODEL_NAME", "openai/gpt-oss-120b")


async def generate_sql(system_prompt: str, question: str, attempts: str = '') -> str:
    if not aclient.api_key:
        raise ModelUnavailableError("API_MODEL не задан")

    user_content = question if not attempts else f"{question}\n\n{attempts}"
    logger.info("LLM request: model=%s base_url=%s", MODEL_NAME, aclient.base_url)

    try:
        response = await aclient.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=0,
            max_tokens=2048,
        )
    except APIConnectionError as e:
        raise ModelUnavailableError(f"Нет связи с провайдером: {e}") from e
    except APITimeoutError as e:
        raise ModelUnavailableError(f"Таймаут провайдера: {e}") from e
    except APIStatusError as e:
        body = getattr(e, "response", None)
        text = body.text[:300] if body is not None else str(e)
        if e.status_code >= 500 or e.status_code == 429:
            raise ModelUnavailableError(f"Провайдер {e.status_code}: {text}") from e
        raise ModelResponseError(f"Провайдер отклонил запрос {e.status_code}: {text}") from e

    content = response.choices[0].message.content or ""
    logger.info("LLM response content: %r", content[:500])
    if not content.strip():
        raise ModelResponseError(f"Провайдер вернул пустой ответ: {response.model_dump()}")
    return content