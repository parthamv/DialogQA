from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import requests

from dialogqa.core.env import load_env


def _sha256_text(text: str) -> str:
	return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _json_hash(obj: object) -> str:
	return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _cosine(a: list[float], b: list[float]) -> float:
	if not a or not b:
		return 0.0
	if len(a) != len(b):
		m = min(len(a), len(b))
		a = a[:m]
		b = b[:m]
	sum_ab = sum(x*y for x, y in zip(a, b))
	sum_a = sum(x*x for x in a) ** 0.5
	sum_b = sum(y*y for y in b) ** 0.5
	if sum_a == 0 or sum_b == 0:
		return 0.0
	return sum_ab / (sum_a * sum_b)


@dataclass
class ParaphraseResult:
	text: str
	provider: str
	meta: Dict


class ParaphraseProvider:
	def paraphrase(self, text: str, style: Optional[str] = None, locale: Optional[str] = None, seed: int = 42) -> ParaphraseResult:
		raise NotImplementedError

	def embed(self, text: str) -> list[float]:
		raise NotImplementedError


class HeuristicProvider(ParaphraseProvider):
	# Minimal fallback; does not rely on external APIs
	_SYN: Dict[str, list[str]] = {
		"find": ["locate", "look for", "search for"],
		"best": ["top", "most suitable", "optimal"],
		"savings": ["deposit", "saving"],
		"rate": ["interest rate", "yield"],
	}

	def paraphrase(self, text: str, style: Optional[str] = None, locale: Optional[str] = None, seed: int = 42) -> ParaphraseResult:
		import random, re
		rng = random.Random(seed + int(_sha256_text(text)[:6], 16))
		def repl(m: re.Match[str]) -> str:
			w = m.group(0)
			k = w.lower()
			if k in self._SYN:
				cand = self._SYN[k]
				c = rng.choice(cand)
				if w[0].isupper():
					c = c.capitalize()
				return c
			return w
		p = re.sub(r"[A-Za-z]+", repl, text)
		return ParaphraseResult(text=p, provider="heuristic", meta={})

	def embed(self, text: str) -> list[float]:
		# Deterministic toy embedding via hashing; only for gating fallback
		h = hashlib.sha256(text.encode("utf-8")).digest()
		# 32 bytes → 16 floats
		vec = [(h[i] / 255.0) for i in range(16)]
		return vec


class OpenAIProvider(ParaphraseProvider):
	def __init__(self, model: str = "gpt-4o-mini", base_url: str = "https://api.openai.com/v1"):
		load_env()
		self.model = model
		self.base_url = base_url
		self.api_key = os.getenv("OPENAI_API_KEY")
		if not self.api_key:
			raise RuntimeError("OPENAI_API_KEY not set for OpenAIProvider")

	def paraphrase(self, text: str, style: Optional[str] = None, locale: Optional[str] = None, seed: int = 42) -> ParaphraseResult:
		url = f"{self.base_url}/chat/completions"
		headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
		style_hint = f" style: {style}." if style else ""
		locale_hint = f" locale: {locale}." if locale else ""
		prompt = (
			"Paraphrase the user's message preserving factual meaning, avoiding hallucinations," 
			" keeping intent unchanged." + style_hint + locale_hint + ""
		)
		payload = {
			"model": self.model,
			"messages": [
				{"role": "system", "content": prompt},
				{"role": "user", "content": text},
			],
			"temperature": 0.3,
			"seed": seed,
		}
		resp = requests.post(url, json=payload, headers=headers, timeout=60)
		resp.raise_for_status()
		data = resp.json()
		out = data.get("choices", [{}])[0].get("message", {}).get("content", text)
		return ParaphraseResult(text=out.strip(), provider="openai", meta={"model": self.model})

	def embed(self, text: str) -> list[float]:
		url = f"{self.base_url}/embeddings"
		headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
		payload = {"model": "text-embedding-3-small", "input": text}
		r = requests.post(url, json=payload, headers=headers, timeout=60)
		r.raise_for_status()
		vec = r.json()["data"][0]["embedding"]
		return vec


class BackTranslateProvider(ParaphraseProvider):
	def __init__(self, model: str = "gpt-4o-mini", pivot: str = "es", base_url: str = "https://api.openai.com/v1"):
		self.inner = OpenAIProvider(model=model, base_url=base_url)
		self.pivot = pivot

	def paraphrase(self, text: str, style: Optional[str] = None, locale: Optional[str] = None, seed: int = 42) -> ParaphraseResult:
		# en → pivot → en using the same model
		to_pivot = self.inner.paraphrase(f"Translate to {self.pivot}: {text}", style=None, locale=None, seed=seed)
		back = self.inner.paraphrase(f"Translate to English: {to_pivot.text}", style=style, locale=locale, seed=seed)
		return ParaphraseResult(text=back.text, provider="backtranslation", meta={"pivot": self.pivot, "model": self.inner.model})

	def embed(self, text: str) -> list[float]:
		return self.inner.embed(text)


def get_provider(name: str, model: Optional[str] = None, **kwargs) -> ParaphraseProvider:
	name = (name or "heuristic").lower()
	if name == "openai":
		return OpenAIProvider(model=model or "gpt-4o-mini")
	if name in {"backtranslation", "back-translation", "back"}:
		pivot = kwargs.get("pivot", "es")
		return BackTranslateProvider(model=model or "gpt-4o-mini", pivot=pivot)
	return HeuristicProvider()


class ParaphraseCache:
	def __init__(self, cache_dir: str = "reports/cache"):
		self.cache = Path(cache_dir)
		self.cache.mkdir(parents=True, exist_ok=True)

	def _path(self, key: str) -> Path:
		return self.cache / f"para_{key}.json"

	def get(self, key_obj: Dict) -> Optional[str]:
		key = _json_hash(key_obj)
		p = self._path(key)
		if p.exists():
			try:
				with open(p, "r", encoding="utf-8") as f:
					j = json.load(f)
				return j.get("text")
			except Exception:
				return None
		return None

	def set(self, key_obj: Dict, text: str) -> None:
		key = _json_hash(key_obj)
		p = self._path(key)
		with open(p, "w", encoding="utf-8") as f:
			json.dump({"text": text, "ts": int(time.time())}, f, ensure_ascii=False)


def similarity(provider: ParaphraseProvider, a: str, b: str) -> float:
	try:
		va = provider.embed(a)
		vb = provider.embed(b)
		return _cosine(va, vb)
	except Exception:
		return 0.0 