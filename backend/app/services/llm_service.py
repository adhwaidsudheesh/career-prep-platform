import json
import logging
import httpx
from app.core.config import Settings

logger = logging.getLogger(__name__)


class LLMService:
    """Optional LLM hook behind LLM_PROVIDER env flag. Disabled by default."""

    def __init__(self, settings: Settings):
        self.settings = settings

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict | None:
        if self.settings.llm_provider.lower() not in {"openai", "openai-compatible"}:
            return None
        if not self.settings.openai_api_key:
            return None
        payload = {
            "model": self.settings.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
                response = await client.post(
                    f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                    json=payload,
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except Exception as exc:
            logger.warning("LLM request failed; continuing with deterministic analysis: %s", exc)
            return None
