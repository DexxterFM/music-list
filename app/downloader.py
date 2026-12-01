"""Fila de downloads: busca, baixa e converte para MP3 com yt-dlp + ffmpeg."""

from __future__ import annotations

import os
import queue
import re
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

import yt_dlp

from . import smart_search
from .store import DOWNLOADS_DIR, library, new_id, now

FFMPEG_DIR = Path(__import__("os").environ.get("MUSIC_LIST_ROOT", Path(__file__).resolve().parent.parent)) / "tools" / "ffmpeg"
BITRATE = "320"  # kbps

_INVALID_FS = re.compile(r'[^\w\s.()\[\]-]', re.UNICODE)
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def _safe_filename(name: str) -> str:
    name = _INVALID_FS.sub("", name or "")
    name = re.sub(r"\s+", " ", name).strip(" .")
    stem = (name.rsplit(".", 1)[0] if "." in name else name).upper()
    if stem in _RESERVED:
        name = "_" + name
    if len(name) > 80:
        name = name[:80].rstrip(" .")
    return name or "musica"


def _unique_path(title: str, video_id: str) -> Path:
    base = _safe_filename(title)
    path = DOWNLOADS_DIR / f"{base}.mp3"
    if path.exists():
        # Arquivo existente de outro vídeo -> sufixa com o id
        path = DOWNLOADS_DIR / f"{base} [{video_id}].mp3"
    return path


def _fmt_duration(seconds: float | None) -> str:
    if not seconds:
        return ""
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


class DownloadQueue:
    """Processa trabalhos de download sequencialmente (uma música por vez)."""

    def __init__(self) -> None:
        self.jobs: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._q: queue.Queue[str] = queue.Queue()
        self._lock = threading.RLock()
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    # ---------- API ----------

    def add(self, query: str | None = None, url: str | None = None,
            playlist_id: str | None = None) -> dict[str, Any]:
        job_id = new_id()
        job = {
            "id": job_id,
            "query": query or "",
            "url": url or "",
            "playlist_id": playlist_id,
            "status": "queued",
            "status_pt": "Na fila",
            "progress": 0.0,
            "speed": "",
            "eta": "",
            "title": "",
            "error": "",
            "track_id": None,
            "created_at": now(),
        }
        with self._lock:
            self.jobs[job_id] = job
            self._order.append(job_id)
        self._q.put(job_id)
        return dict(job)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            active = [self.jobs[j] for j in self._order if j in self.jobs]
            # Mantém só os 30 mais recentes (concluídos/erros velores são descartados)
            visible = [dict(j) for j in reversed(active[-30:])]
            return visible

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self.jobs.get(job_id)
            if job and job["status"] == "queued":
                job["status"] = "cancelled"
                job["status_pt"] = "Cancelado"
                return True
            return False

    # ---------- Worker ----------

    def _set(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            if job_id in self.jobs:
                self.jobs[job_id].update(fields)

    def _run(self) -> None:
        while True:
            job_id = self._q.get()
            with self._lock:
                job = self.jobs.get(job_id)
                if not job or job["status"] == "cancelled":
                    continue
            try:
                self._process(job_id)
            except Exception as exc:  # noqa: BLE001
                self._set(
                    job_id,
                    status="error",
                    status_pt="Erro",
                    error=str(exc)[:300],
                    progress=0,
                )

    def _process(self, job_id: str) -> None:
        job = self.jobs[job_id]
        query, url = job["query"], job["url"]

        # 1) Resolver a música (busca inteligente quando não há URL)
        if not url:
            self._set(job_id, status="searching", status_pt="Buscando...")
            target_url = None
            picked = smart_search.best_match(query)
            if not picked:
                raise RuntimeError(f"Nenhuma música encontrada para: {query}")
            url = picked["url"]
            target_url = url
            self._set(
                job_id,
                title=picked["title"],
                status_pt=f"Escolhido: {picked['title'][:60]}",
            )
        else:
            target_url = url

        # 2) Baixar + converter
        progress_hook = self._make_hook(job_id)
        opts: dict[str, Any] = {
            "format": "bestaudio/best",
            "outtmpl": str(DOWNLOADS_DIR / "%(id)s.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "ffmpeg_location": str(FFMPEG_DIR),
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": BITRATE,
                }
            ],
            "progress_hooks": [progress_hook],
            "postprocessor_hooks": [self._make_pp_hook(job_id)],
            "writethumbnail": False,
            "addmetadata": True,
            "overwrites": True,
        }

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target_url, download=True)

        if info is None:
            raise RuntimeError("Falha ao obter informações do vídeo")

        # 3) Localizar o MP3 final
        video_id = info.get("id") or new_id()
        requested = info.get("requested_downloads") or []
        filepath = None
        if requested:
            filepath = requested[0].get("filepath")
        if not filepath or not Path(filepath).exists():
            candidates = list(DOWNLOADS_DIR.glob(f"{video_id}.*"))
            if not candidates:
                raise RuntimeError("Arquivo baixado não encontrado")
            filepath = candidates[0]
        filepath = Path(filepath)

        # 4) Renomear para nome legível (com fallback seguro)
        title = info.get("title") or filepath.stem
        try:
            final_path = _unique_path(title, video_id)
            if Path(filepath) != final_path:
                if final_path.exists():
                    try:
                        final_path.unlink()
                    except OSError:
                        final_path = filepath  # mantém o nome do id
                if Path(filepath) != final_path:
                    filepath.replace(final_path)
        except (OSError, ValueError):
            # Nome inválido no Windows: mantém o nome baseado no id do vídeo
            final_path = filepath

        # 5) Registrar na biblioteca
        track = {
            "id": video_id,
            "title": title,
            "uploader": info.get("uploader") or info.get("channel") or "",
            "duration": int(info.get("duration") or 0),
            "source_url": info.get("webpage_url") or target_url,
            "filename": final_path.name,
            "url": "/media/" + urllib.parse.quote(final_path.name),
            "size": final_path.stat().st_size,
            "bitrate": BITRATE,
            "added_at": now(),
        }
        library.upsert(track)

        # 6) Adicionar automaticamente na playlist escolhida
        if job.get("playlist_id"):
            from .main import add_track_to_playlist  # import tardio (evita ciclo)

            add_track_to_playlist(job["playlist_id"], video_id)

        self._set(
            job_id,
            status="done",
            status_pt="Concluído",
            progress=100.0,
            track_id=video_id,
            title=title,
            speed="",
            eta="",
        )

    # ---------- Progresso ----------

    def _make_hook(self, job_id: str):
        def hook(d: dict[str, Any]) -> None:
            status = d.get("status")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                pct = (done / total * 100) if total else 0
                speed = d.get("speed") or 0
                eta = d.get("eta")
                self._set(
                    job_id,
                    status="downloading",
                    status_pt="Baixando MP3...",
                    progress=round(pct, 1),
                    speed=f"{speed / 1_000_000:.1f} MB/s" if speed else "",
                    eta=_fmt_duration(eta),
                )
            elif status == "finished":
                self._set(
                    job_id,
                    status="converting",
                    status_pt="Convertendo para MP3...",
                    progress=100.0,
                    speed="",
                    eta="",
                )

        return hook

    def _make_pp_hook(self, job_id: str):
        def hook(d: dict[str, Any]) -> None:
            if d.get("status") == "finished":
                self._set(job_id, status_pt="Finalizando...")

        return hook


queue_instance = DownloadQueue()
