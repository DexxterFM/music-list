"""Persistência simples em JSON (biblioteca, playlists e fila)."""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__import__("os").environ.get("MUSIC_LIST_ROOT", Path(__file__).resolve().parent.parent))
DATA_DIR = PROJECT_ROOT / "data"
DOWNLOADS_DIR = DATA_DIR / "downloads"


class JsonStore:
    """Store thread-safe de listas em JSON."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._data: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._data = []
        else:
            self._data = []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp.replace(self.path)

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self._data]

    def get(self, item_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._data:
                if item.get("id") == item_id:
                    return dict(item)
        return None

    def find(self, **criteria: Any) -> dict[str, Any] | None:
        with self._lock:
            for item in self._data:
                if all(item.get(k) == v for k, v in criteria.items()):
                    return dict(item)
        return None

    def upsert(self, item: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for i, existing in enumerate(self._data):
                if existing.get("id") == item.get("id"):
                    self._data[i] = {**existing, **item}
                    self._save()
                    return dict(self._data[i])
            self._data.append(item)
            self._save()
            return dict(item)

    def remove(self, item_id: str) -> bool:
        with self._lock:
            before = len(self._data)
            self._data = [i for i in self._data if i.get("id") != item_id]
            if len(self._data) != before:
                self._save()
                return True
            return False

    def mutate(self, fn) -> Any:
        """Aplica uma mutação sob lock e persiste o resultado."""
        with self._lock:
            result = fn(self._data)
            self._save()
            return result


class JsonObjectStore:
    """Store thread-safe para um único objeto JSON persistente."""

    def __init__(self, path: Path, default: dict[str, Any]) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._default = dict(default)
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                value = json.loads(self.path.read_text(encoding="utf-8"))
                self._data = value if isinstance(value, dict) else {}
            except (json.JSONDecodeError, OSError):
                self._data = {}
        self._data = {**self._default, **self._data}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def get(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def update(self, fields: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._data.update(fields)
            self._save()
            return dict(self._data)


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def now() -> float:
    return time.time()


# Instâncias globais
library = JsonStore(DATA_DIR / "library.json")
playlists = JsonStore(DATA_DIR / "playlists.json")
profile = JsonObjectStore(DATA_DIR / "profile.json", {"display_name": ""})
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
