from os import getenv
import logging

from openai import AsyncOpenAI, APIConnectionError, APITimeoutError, APIStatusError
from fastapi import HTTPException


logger = logging.getLogger(__name__)

aclient = AsyncOpenAI(
    base_url=getenv("MODEL_BASE_URL", "http://ollama:11434/v1"),
    api_key=getenv("API_MODEL"),
    timeout=60.0,
)

MODEL_NAME = getenv("MODEL_NAME", "distil-qwen3-4b-text2sql")


async def generate_sql(system_prompt: str, question: str, attempts: str = '') -> str:
    try:
        user_content = question if not attempts else f"{question}\n\n{attempts}"
        logger.debug("Create promts")
        response = await aclient.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            temperature=0,
            max_tokens=512,
        )
    except APIConnectionError:
        raise HTTPException(503, "Ollama недоступна")
    except APITimeoutError:
        raise HTTPException(504, "Тайм-аут модели")
    except APIStatusError as e:
        raise HTTPException(502, f"Ошибка Ollama: {e}")

    content = response.choices[0].message.content or ""
    if not content.strip():
        raise HTTPException(502, "Модель вернула пустой ответ")
    return content