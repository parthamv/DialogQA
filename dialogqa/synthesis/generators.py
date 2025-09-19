from __future__ import annotations

import copy
import random
import re
from typing import Dict, List, Optional, Sequence, Tuple, Set

from dialogqa.synthesis.providers import get_provider, ParaphraseCache, similarity


_PARAPHRASE_MAP: Dict[str, List[str]] = {
    "find": ["locate", "look for", "search for"],
    "best": ["top", "most suitable", "optimal"],
    "savings": ["deposit", "saving"],
    "rate": ["interest rate", "yield"],
    "balance": ["account balance", "current balance"],
    "block": ["freeze", "disable", "lock"],
    "card": ["debit card", "bank card"],
}

_US_UK_SPELLINGS: List[tuple[str, str]] = [
    ("color", "colour"),
    ("center", "centre"),
    ("organize", "organise"),
    ("analyze", "analyse"),
    ("recognize", "recognise"),
]

_STYLE_PREFIX: Dict[str, str] = {
    "polite": "Please ",
    "concise": "",
    "slangy": "Yo, ",
}


def _paraphrase(text: str, rng: random.Random) -> str:
    def repl(match: re.Match[str]) -> str:
        word = match.group(0)
        key = word.lower()
        if key in _PARAPHRASE_MAP:
            cand = _PARAPHRASE_MAP[key]
            choice = rng.choice(cand)
            if word[0].isupper():
                choice = choice.capitalize()
            return choice
        return word

    return re.sub(r"[A-Za-z]+", repl, text)


def _locale_mutate(text: str, locale: str) -> str:
    t = text
    if locale == "en-GB":
        for us, uk in _US_UK_SPELLINGS:
            t = re.sub(rf"\b{us}\b", uk, t, flags=re.IGNORECASE)
    elif locale == "en-US":
        for us, uk in _US_UK_SPELLINGS:
            t = re.sub(rf"\b{uk}\b", us, t, flags=re.IGNORECASE)
    return t


def _style_mutate(text: str, style: str) -> str:
    prefix = _STYLE_PREFIX.get(style, "")
    if prefix and not text.lower().startswith(prefix.strip().lower()):
        return f"{prefix}{text[0].lower() if prefix and text and text[0].isupper() else ''}{text[1:] if text else ''}".strip()
    return text


def _inject_errors(text: str, rng: random.Random, prob: float) -> str:
    if prob <= 0:
        return text
    chars = list(text)
    for i in range(len(chars)):
        if rng.random() < prob:
            op = rng.choice(["drop", "swap", "dup"])  # simple noise
            if op == "drop":
                chars[i] = ""
            elif op == "swap" and i + 1 < len(chars):
                chars[i], chars[i + 1] = chars[i + 1], chars[i]
            elif op == "dup":
                chars[i] = chars[i] * 2
    return "".join(chars)


def _slot_fill(text: str, slots: Dict[str, Sequence[str]] | None, rng: random.Random) -> str:
    if not slots:
        return text
    def repl(m: re.Match[str]) -> str:
        key = m.group(1)
        values = slots.get(key)
        if not values:
            return m.group(0)
        return str(rng.choice(list(values)))
    return re.sub(r"\{([A-Za-z0-9_\-]+)\}", repl, text)


# synthesis with providers and gates

def _generate_paraphrases(
    utterances: List[str],
    k: int,
    provider_name: Optional[str],
    provider_model: Optional[str],
    style: Optional[str],
    locale: Optional[str],
    min_sim: float,
    max_sim: float,
    seen: Set[str],
    cache: ParaphraseCache,
    seed: int,
) -> List[str]:
    if k <= 0:
        return []
    prov = get_provider(provider_name or "heuristic", model=provider_model)
    out: List[str] = []
    for u in utterances:
        base = u
        for i in range(k):
            key = {"p": provider_name or "heuristic", "m": provider_model or "", "u": base, "i": i, "s": seed, "st": style or "", "loc": locale or ""}
            cached = cache.get(key)
            if cached:
                cand = cached
            else:
                cand = prov.paraphrase(base, style=style, locale=locale, seed=seed + i).text
                cache.set(key, cand)
            # Quality gates
            sim = similarity(prov, base, cand)
            if sim < min_sim or sim > max_sim:
                continue
            if cand in seen:
                continue
            seen.add(cand)
            out.append(cand)
    return out


def synthesize_playbook(
    playbook: Dict,
    paraphrase_k: int = 0,
    styles: Optional[Sequence[str]] = None,
    locales: Optional[Sequence[str]] = None,
    noise_prob: float = 0.0,
    slots: Optional[Dict[str, Sequence[str]]] = None,
    seed: int = 42,
    provider: Optional[str] = None,
    provider_model: Optional[str] = None,
    min_sim: float = 0.75,
    max_sim: float = 0.97,
    cache_dir: str = "reports/cache",
) -> Dict:
    rng = random.Random(seed)
    base = copy.deepcopy(playbook)
    base.setdefault("metadata", {})
    base["metadata"].setdefault("synth", {
        "paraphrase_k": paraphrase_k,
        "styles": list(styles or []),
        "locales": list(locales or []),
        "noise_prob": noise_prob,
        "provider": provider or "heuristic",
        "provider_model": provider_model or "",
        "min_sim": min_sim,
        "max_sim": max_sim,
    })

    scenarios = list(base.get("scenarios", []))
    out_scenarios: List[Dict] = scenarios[:]
    cache = ParaphraseCache(cache_dir)

    for sc in scenarios:
        variants: List[Dict] = []
        # Precompute paraphrases per step if provider is set and paraphrase_k > 0
        if paraphrase_k > 0:
            step_utts = [st.get("user_utterance", "") for st in sc.get("steps", [])]
            seen: Set[str] = set(step_utts)
            gen_map: List[List[str]] = []
            for utt in step_utts:
                # Generate k paraphrases for each step utterance
                outs = _generate_paraphrases([utt], paraphrase_k, provider, provider_model, None, None, min_sim, max_sim, seen, cache, seed)
                gen_map.append(outs)
            # Build paraphrase variants (one per index across steps, use original if none)
            for i in range(paraphrase_k):
                v = copy.deepcopy(sc)
                for s_idx, st in enumerate(v.get("steps", [])):
                    alt_list = gen_map[s_idx]
                    if i < len(alt_list):
                        new_txt = alt_list[i]
                    else:
                        new_txt = st.get("user_utterance", "")
                    # optional noise/slots
                    new_txt = _slot_fill(new_txt, slots, rng)
                    if noise_prob > 0:
                        new_txt = _inject_errors(new_txt, rng, noise_prob)
                    st["user_utterance"] = new_txt
                v["id"] = f"{sc.get('id','sc')}_para{i+1}"
                variants.append(v)
        # Style variants
        for style in (styles or []):
            v = copy.deepcopy(sc)
            v["persona"] = v.get("persona") or {}
            v["persona"]["style"] = style
            for st in v.get("steps", []):
                txt = st.get("user_utterance", "")
                if provider:
                    # style-aware paraphrase per step
                    gen = _generate_paraphrases([txt], 1, provider, provider_model, style, None, min_sim, max_sim, set(), cache, seed)
                    txt = gen[0] if gen else _style_mutate(txt, style)
                else:
                    txt = _style_mutate(txt, style)
                txt = _slot_fill(txt, slots, rng)
                if noise_prob > 0:
                    txt = _inject_errors(txt, rng, noise_prob)
                st["user_utterance"] = txt
            v["id"] = f"{sc.get('id','sc')}_style_{style}"
            variants.append(v)
        # Locale variants
        for loc in (locales or []):
            v = copy.deepcopy(sc)
            for st in v.get("steps", []):
                txt = st.get("user_utterance", "")
                if provider:
                    gen = _generate_paraphrases([txt], 1, provider, provider_model, None, loc, min_sim, max_sim, set(), cache, seed)
                    txt = gen[0] if gen else _locale_mutate(txt, loc)
                else:
                    txt = _locale_mutate(txt, loc)
                txt = _slot_fill(txt, slots, rng)
                if noise_prob > 0:
                    txt = _inject_errors(txt, rng, noise_prob)
                st["user_utterance"] = txt
            v["id"] = f"{sc.get('id','sc')}_loc_{loc}"
            variants.append(v)

        out_scenarios.extend(variants)

    base["scenarios"] = out_scenarios
    return base 