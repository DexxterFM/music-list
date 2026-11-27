"""Busca inteligente com pontuação automática (melhor correspondência)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import yt_dlp

SEARCH_LIMIT = 10

# Marcadores que indicam versões indesejadas de uma música
_NEGATIVE_PATTERNS = re.compile(
    r"\b(cover|karaoke|nightcore|slowed|sped up|8d|remix|instrumental|"
    r"live|acapella|reaction|tutorial|full album|playlist|diss track)\b",
    re.IGNORECASE,
)
_POSITIVE_PATTERNS = re.compile(
    r"\b(official|original|audio|lyrics|lyric video)\b", re.IGNORECASE
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9\s]", " ", text.lower())


def _tokens(text: str) -> list[str]:
    return [t for t in normalize(text).split() if t]


def score(query: str, entry: dict[str, Any]) -> float:
    """Pontua de 0 a 1 o quão bem o resultado corresponde à busca."""
    title = entry.get("title") or ""
    q_tokens = _tokens(query)
    t_tokens = set(_tokens(title))
    if not q_tokens:
        return 0.0

    covered = sum(1 for tok in q_tokens if tok in t_tokens)
    result = covered / len(q_tokens)

    # Todos os termos presentes, em ordem aproximada
    norm_title = normalize(title)
    pos = -1
    in_order = True
    for tok in q_tokens:
        found = norm_title.find(tok, pos + 1)
        if found < 0:
            in_order = False
            break
        pos = found
    if in_order and covered == len(q_tokens):
        result += 0.25

    # Duração típica de música (30s a 8min)
    duration = entry.get("duration") or 0
    if duration:
        if 30 <= duration <= 480:
            result += 0.15
        elif duration > 1200:
            result -= 0.3

    # Popularidade
    views = entry.get("view_count") or 0
    if views:
        result += min(views / 5_000_000, 0.15)

    # Qualidade do título
    if _NEGATIVE_PATTERNS.search(title):
        result -= 0.35
    if _POSITIVE_PATTERNS.search(title):
        result += 0.1

    return round(max(0.0, min(result, 1.0)), 3)


def search(query: str, limit: int = SEARCH_LIMIT) -> list[dict[str, Any]]:
    """Busca no YouTube e devolve resultados ordenados por relevância."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)

    entries = (info or {}).get("entries") or []
    results: list[dict[str, Any]] = []
    for entry in entries:
        if not entry:
            continue
        video_id = entry.get("id")
        if not video_id:
            continue
        duration = entry.get("duration")
        results.append(
            {
                "id": video_id,
                "title": entry.get("title") or "(sem título)",
                "uploader": entry.get("channel") or entry.get("uploader") or "",
                "duration": int(duration) if duration else None,
                "view_count": entry.get("view_count"),
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "thumbnail": f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
                "score": score(query, entry),
            }
        )

    results.sort(key=lambda r: r["score"], reverse=True)
    if results:
        results[0]["best"] = True
    return results


def best_match(query: str) -> dict[str, Any] | None:
    results = search(query, limit=5)
    return results[0] if results else None
