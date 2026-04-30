"""
Two analysis backends, same output schema. Now operates on RawDoc
(platform-agnostic) and tags each result with its product category.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Protocol

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from . import config
from .categorizer import categorize
from .scrapers.base import RawDoc

log = logging.getLogger(__name__)


@dataclass
class AnalyzedDoc:
    id: str
    platform: str
    permalink: str
    created_iso: str
    brand: str
    product_terms: List[str]
    pain_points: List[str]
    sentiment: float
    quote: str
    score: int
    categories: List[str] = field(default_factory=list)   # subset of singlet/tee/tights
    primary_category: str = ""
    raw_excerpt: str = ""
    extra: Dict = field(default_factory=dict)


class Analyzer(Protocol):
    def analyze(self, doc: RawDoc) -> AnalyzedDoc: ...


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


# ---------------------------- Local backend ------------------------------- #

class LocalAnalyzer:
    def __init__(self, taxonomy: Dict[str, List[str]] | None = None):
        self.vader = SentimentIntensityAnalyzer()
        self.taxonomy = taxonomy or config.PAIN_POINT_TAXONOMY
        self._lex = {cat: [k.lower() for k in kws] for cat, kws in self.taxonomy.items()}

    def _pain_points(self, text: str) -> List[str]:
        text_l = text.lower()
        return [c for c, kws in self._lex.items() if any(k in text_l for k in kws)]

    def _best_quote(self, text: str, pain_points: List[str]) -> str:
        sentences = [s.strip() for s in _SENT_SPLIT.split(text) if 20 < len(s) < 240]
        if not sentences:
            return text[:240]
        kws = [kw for cat in pain_points for kw in self._lex.get(cat, [])]
        if not kws:
            return min(sentences, key=lambda s: self.vader.polarity_scores(s)["compound"])[:240]
        return max(sentences, key=lambda s: sum(1 for kw in kws if kw in s.lower()))[:240]

    def analyze(self, doc: RawDoc) -> AnalyzedDoc:
        text = doc.fulltext
        pp = self._pain_points(text)
        sent = self.vader.polarity_scores(text)["compound"]
        brand_counts = {b: text.lower().count(b.lower()) for b in doc.matched_brands}
        primary_brand = max(brand_counts, key=brand_counts.get) if brand_counts else "Unknown"
        cats, primary_cat = categorize(text)
        return AnalyzedDoc(
            id=doc.id,
            platform=doc.platform,
            permalink=doc.permalink,
            created_iso=datetime.fromtimestamp(doc.created_utc or 0, tz=timezone.utc).isoformat(),
            brand=primary_brand,
            product_terms=doc.matched_products,
            pain_points=pp,
            sentiment=round(sent, 3),
            quote=self._best_quote(text, pp),
            score=doc.score,
            categories=cats,
            primary_category=primary_cat,
            raw_excerpt=text[:600],
            extra=doc.extra,
        )


# ---------------------------- LLM backend --------------------------------- #

_LLM_SYSTEM = """You are tagging a public discussion about running apparel.
Return STRICT JSON only, no prose. Schema:
{{
  "brand": string,
  "pain_points": string[],
  "sentiment": number,
  "quote": string,
  "category": string   // one of: "singlet", "tee", "tights", or "" if unclear
}}
Pain-point labels SHOULD prefer this taxonomy: {taxonomy_keys}. You may
add ONE new label if a clear theme isn't covered. The quote MUST be
copied verbatim from the input and be <= 240 chars."""


class LLMAnalyzer:
    def __init__(self, provider: str):
        self.provider = provider
        if provider == "claude":
            import anthropic
            if not config.ANTHROPIC_API_KEY:
                raise RuntimeError("ANTHROPIC_API_KEY missing for backend=claude")
            self.client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
            self.model = "claude-sonnet-4-6"
        elif provider == "openai":
            from openai import OpenAI
            if not config.OPENAI_API_KEY:
                raise RuntimeError("OPENAI_API_KEY missing for backend=openai")
            self.client = OpenAI(api_key=config.OPENAI_API_KEY)
            self.model = "gpt-4o-mini"
        else:
            raise ValueError(f"Unknown provider: {provider}")

    def _system(self) -> str:
        return _LLM_SYSTEM.format(taxonomy_keys=", ".join(config.PAIN_POINT_TAXONOMY))

    def _ask(self, text: str) -> dict:
        if self.provider == "claude":
            msg = self.client.messages.create(
                model=self.model, max_tokens=600,
                system=self._system(),
                messages=[{"role": "user", "content": text}],
            )
            raw = msg.content[0].text
        else:
            resp = self.client.chat.completions.create(
                model=self.model,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": self._system()},
                    {"role": "user", "content": text},
                ],
            )
            raw = resp.choices[0].message.content
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?", "", raw).rstrip("`").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            log.warning("LLM returned non-JSON: %s", e)
            return {}

    def analyze(self, doc: RawDoc) -> AnalyzedDoc:
        text = doc.fulltext[:4000]
        result = self._ask(text)

        # LLM-suggested category, but fall back to lexicon if the LLM didn't return one.
        llm_cat = (result.get("category") or "").strip().lower()
        cats_from_lex, primary_lex = categorize(text)
        if llm_cat in {"singlet", "tee", "tights"}:
            primary_cat = llm_cat
            cats = list({llm_cat, *cats_from_lex})
        else:
            primary_cat = primary_lex
            cats = cats_from_lex

        return AnalyzedDoc(
            id=doc.id,
            platform=doc.platform,
            permalink=doc.permalink,
            created_iso=datetime.fromtimestamp(doc.created_utc or 0, tz=timezone.utc).isoformat(),
            brand=result.get("brand") or (doc.matched_brands[0] if doc.matched_brands else "Unknown"),
            product_terms=doc.matched_products,
            pain_points=list(result.get("pain_points") or []),
            sentiment=float(result.get("sentiment") or 0.0),
            quote=(result.get("quote") or doc.title)[:240],
            score=doc.score,
            categories=cats,
            primary_category=primary_cat,
            raw_excerpt=text[:600],
            extra=doc.extra,
        )


def get_analyzer(backend: str) -> Analyzer:
    backend = backend.lower()
    if backend == "local":
        return LocalAnalyzer()
    if backend in ("claude", "openai"):
        return LLMAnalyzer(backend)
    raise ValueError(f"Unknown backend '{backend}'. Use local|claude|openai.")


def analyze_all(docs: List[RawDoc], backend: str) -> List[AnalyzedDoc]:
    analyzer = get_analyzer(backend)
    out: List[AnalyzedDoc] = []
    for d in docs:
        try:
            out.append(analyzer.analyze(d))
        except Exception as exc:
            log.warning("Analyzer failed on %s: %s", d.id, exc)
    return out
