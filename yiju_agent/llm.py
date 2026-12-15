from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from pathlib import Path

import yaml


@dataclass
class LLMSettings:
    base_url: str
    api_key: str
    model: str
    enable_thinking: bool
    timeout: float

    @classmethod
    def from_env(cls) -> "LLMSettings":
        return cls.load()

    @classmethod
    def load(cls, path: str | Path | None = None) -> "LLMSettings":
        file_data = _read_config_file(path)
        def pick(name: str, env: str, default: str) -> str:
            if os.environ.get(env):
                return os.environ[env]
            if name in file_data and file_data[name] is not None:
                return str(file_data[name])
            return default

        thinking_raw = os.environ.get("YIJU_ENABLE_THINKING")
        if thinking_raw is None:
            thinking_raw = str(file_data.get("enable_thinking", "false"))
        return cls(
            base_url=pick("base_url", "YIJU_BASE_URL", "http://127.0.0.1:8888/v1"),
            api_key=pick("api_key", "YIJU_API_KEY", "not-needed"),
            model=pick("model", "YIJU_MODEL", "Qwen35/Qwen3.5-397B-A17B-W4A8"),
            enable_thinking=thinking_raw.lower() == "true",
            timeout=float(pick("timeout", "YIJU_TIMEOUT", "180")),
        )



class ChatClient:
    def __init__(self, settings: LLMSettings | None = None, config_path: str | Path | None = None) -> None:
        from openai import OpenAI

        self.settings = settings or LLMSettings.load(config_path)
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


def _read_config_file(path: str | Path | None) -> dict:
    candidates = []
    if path:
        candidates.append(Path(path))
    else:
        candidates.append(Path("config.yaml"))
    for candidate in candidates:
        if candidate.is_file():
            data = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                raise ValueError(f"配置文件必须是对象: {candidate}")
            return data
    if path:
        raise FileNotFoundError(path)
    return {}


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
