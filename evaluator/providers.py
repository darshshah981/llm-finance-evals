"""Provider loading + OpenAI-compatible client.

Both Zhipu (GLM) and MiniMax expose OpenAI-compatible chat completions, so a
single client works for everything, including the judge.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

import yaml
from openai import OpenAI


@dataclass
class Provider:
    name: str
    base_url: str
    api_key: str
    model: str
    temperature: float = 0.0
    max_tokens: int = 4096


def load_providers(path: str) -> dict[str, Provider]:
    with open(path) as f:
        data = yaml.safe_load(f) or {}

    out: dict[str, Provider] = {}
    for name, cfg in (data.get("providers") or {}).items():
        key = os.environ.get(cfg.get("api_key_env", ""), "")
        out[name] = Provider(
            name=name,
            base_url=cfg["base_url"],
            api_key=key,
            model=cfg["model"],
            temperature=cfg.get("temperature", 0.0),
            max_tokens=cfg.get("max_tokens", 4096),
        )
    return out


def load_judge(path: str) -> Provider:
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    cfg = data.get("judge") or {}
    if not cfg:
        raise ValueError("No 'judge' section found in providers config.")
    return Provider(
        name="judge",
        base_url=cfg["base_url"],
        api_key=os.environ.get(cfg.get("api_key_env", ""), ""),
        model=cfg["model"],
        temperature=cfg.get("temperature", 0.0),
        max_tokens=cfg.get("max_tokens", 1024),
    )


class Client:
    """Thin wrapper over the OpenAI SDK that targets any OpenAI-compatible API."""

    def __init__(self, provider: Provider, timeout: float = 90.0):
        self.provider = provider
        self.client = OpenAI(
            base_url=provider.base_url,
            api_key=provider.api_key or "missing-key",
            timeout=timeout,
        )

    @property
    def ready(self) -> bool:
        return bool(self.provider.api_key)

    def chat(self, prompt: str, system: Optional[str] = None, **over) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = self.client.chat.completions.create(
            model=self.provider.model,
            messages=messages,
            temperature=over.get("temperature", self.provider.temperature),
            max_tokens=over.get("max_tokens", self.provider.max_tokens),
        )
        return resp.choices[0].message.content or ""
