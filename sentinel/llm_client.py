"""
LLM API client with support for multiple providers.
"""

import os
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    content: str
    model: str
    usage: "TokenUsage"


@dataclass
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class LLMClient:
    """
    Unified LLM client supporting MiMo, OpenAI-compatible APIs.
    """

    PROVIDER_CONFIGS = {
        "mimo": {
            "base_url": "https://api.xiaomimimo.com/v1",
            "env_key": "MIMO_API_KEY",
        },
        "openai": {
            "base_url": "https://api.openai.com/v1",
            "env_key": "OPENAI_API_KEY",
        },
    }

    def __init__(
        self,
        model: str = "mimo-v2.5-pro",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.model = model
        provider = self._detect_provider(model)

        config = self.PROVIDER_CONFIGS.get(provider, self.PROVIDER_CONFIGS["mimo"])
        self.api_key = api_key or os.environ.get(config["env_key"], "")
        self.base_url = base_url or config["base_url"]

    def _detect_provider(self, model: str) -> str:
        if model.startswith("mimo"):
            return "mimo"
        if model.startswith("gpt") or model.startswith("o1"):
            return "openai"
        return "mimo"

    async def chat(
        self,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Send a chat completion request."""
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            data = resp.json()

            if "error" in data:
                raise RuntimeError(f"LLM API error: {data['error']}")

            choice = data["choices"][0]
            usage = data.get("usage", {})

            return LLMResponse(
                content=choice["message"]["content"],
                model=data.get("model", self.model),
                usage=TokenUsage(
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                ),
            )
