from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from openai import OpenAI


@dataclass
class LLMSettings:
    base_url: str
    api_key: str
    model: str
    enable_thinking: bool
    timeout: float

    @classmethod
    def from_env(cls) -> "LLMSettings":
        return cls(
            base_url=os.environ.get("YIJU_BASE_URL", "http://127.0.0.1:8888/v1"),
            api_key=os.environ.get("YIJU_API_KEY", "not-needed"),
            model=os.environ.get("YIJU_MODEL", "Qwen35/Qwen3.5-397B-A17B-W4A8"),
            enable_thinking=os.environ.get("YIJU_ENABLE_THINKING", "false").lower() == "true",
            timeout=float(os.environ.get("YIJU_TIMEOUT", "180")),
        )


class ChatClient:
    def __init__(self, settings: LLMSettings | None = None) -> None:
        self.settings = settings or LLMSettings.from_env()
        self._client = OpenAI(
            base_url=self.settings.base_url,
            api_key=self.settings.api_key,
            timeout=self.settings.timeout,
        )

    def complete_json(self, system: str, user: str) -> dict:
        response = self._client.chat.completions.create(
            model=self.settings.model,
            temperature=0,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            extra_body={"chat_template_kwargs": {"enable_thinking": self.settings.enable_thinking}},
        )
        content = response.choices[0].message.content or ""
        return parse_json_object(content)


def parse_json_object(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError(f"模型没有返回 JSON 对象: {text[:400]}")
    return json.loads(text[start : end + 1])
