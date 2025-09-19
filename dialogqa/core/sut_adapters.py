from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, Any

import requests
import websockets

from dialogqa.core.env import load_env


@dataclass
class HttpSUT:
    base_url: str

    def send(self, message: str) -> str:
        resp = requests.post(
            f"{self.base_url}/chat",
            json={"message": message},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return str(data.get("reply", data))


@dataclass
class WebSocketSUT:
    url: str

    async def _send_async(self, message: str) -> str:
        async with websockets.connect(self.url, ping_interval=None) as ws:
            await ws.send(message)
            reply = await ws.recv()
            return str(reply)

    def send(self, message: str) -> str:
        return asyncio.get_event_loop().run_until_complete(self._send_async(message))


@dataclass
class EchoMockSUT:
    suffix: str = ""

    def send(self, message: str) -> str:
        return f"{message}{self.suffix}"


@dataclass
class OpenAISUT:
    model: str
    api_key: Optional[str] = None
    system_prompt: Optional[str] = None
    temperature: float = 0.2
    base_url: str = "https://api.openai.com/v1"
    _messages: List[dict] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self):
        load_env()
        if not self.api_key:
            self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY not set and no api_key provided")
        if self.system_prompt:
            self._messages.append({"role": "system", "content": self.system_prompt})

    def send(self, message: str) -> str:
        # Backwards-compat simple send returns only reply
        reply, _usage = self.send_with_usage(message)
        return reply

    def send_with_usage(self, message: str) -> Tuple[str, Dict[str, Any]]:
        self._messages.append({"role": "user", "content": message})
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": self._messages,
            "temperature": self.temperature,
        }
        t0 = time.perf_counter()
        resp = requests.post(url, json=payload, headers=headers, timeout=60)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        resp.raise_for_status()
        data = resp.json()
        try:
            reply = data["choices"][0]["message"]["content"]
        except Exception:
            reply = str(data)
        self._messages.append({"role": "assistant", "content": reply})
        usage = data.get("usage") or {}
        # Normalize usage fields
        usage_norm = {
            "latency_ms": dt_ms,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        }
        return reply, usage_norm