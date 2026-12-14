from os import getenv
import logging

from openai import AsyncOpenAI, APIConnectionError, APITimeoutError, APIStatusError
from app.api.exceptions import ModelUnavailableError, ModelResponseError

logger = logging.getLogger(__name__)

aclient = AsyncOpenAI(
    base_url=getenv("MODEL_BASE_URL", "https://api.mistral.ai/v1"),
    api_key=getenv("API_MODEL"),
    timeout=60.0,
)

MODEL_NAME = getenv("MODEL_NAME", "mistral-small-latest")


async def generate_sql(system_prompt: str, question: str, attempts: str = '') -> str:
    if not aclient.api_key:
        raise ModelUnavailableError("API_MODEL не задан")

    user_content = question if not attempts else f"{question}\n\n{attempts}"
    logger.info("Mistral request: model=%s base_url=%s", MODEL_NAME, aclient.base_url)
    try:
        response = await aclient.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=0,
            max_tokens=2048
        )
    except APIConnectionError as e:
        raise ModelUnavailableError(f"Нет связи с Mistral: {e}") from e
    except APITimeoutError as e:
        raise ModelUnavailableError(f"Таймаут Mistral: {e}") from e
    except APIStatusError as e:
        body = getattr(e, "response", None)
        text = body.text[:300] if body is not None else str(e)
        if e.status_code >= 500 or e.status_code == 429:
            raise ModelUnavailableError(f"Mistral {e.status_code}: {text}") from e
        raise ModelResponseError(f"Mistral отклонил запрос {e.status_code}: {text}") from e

    logger.info("LLM response: %s", response.model_dump())
    content = response.choices[0].message.content or ""
    if not content.strip():
        raise ModelResponseError(f"Провайдер вернул пустой ответ: {response.model_dump()}")
    return content