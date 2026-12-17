import httpx

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


async def generate_with_groq(prompt: str) -> str | None:
    if not settings.groq_api_key:
        return None

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a financial information assistant. "
                                "Use only supplied data. Never invent prices or news."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
    except httpx.HTTPError as exc:
        logger.error("Groq API request failed: %s", exc)
        return None
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        logger.error("Unexpected Groq API response: %s", exc)
        return None

