"""API do app de listas de música (FastAPI)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import smart_search
from .downloader import queue_instance
from .store import DOWNLOADS_DIR, library, new_id, now, playlists, profile

BASE_DIR = Path(__import__("os").environ.get("MUSIC_LIST_ROOT", Path(__file__).resolve().parent.parent))
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Music List", version="1.0")

app.mount("/media", StaticFiles(directory=str(DOWNLOADS_DIR), check_dir=False), name="media")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR), check_dir=False), name="static")


# ---------------- Modelos ----------------

class DownloadRequest(BaseModel):
    query: str | None = None
    url: str | None = None
    playlist_id: str | None = None


class PlaylistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PlaylistUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ProfileUpdate(BaseModel):
    display_name: str = Field(default="", max_length=80)


class TrackRequest(BaseModel):
    track_id: str


class ReorderRequest(BaseModel):
    order: list[str]


# ---------------- Playlists (helpers usados também pelo downloader) ----------------

def add_track_to_playlist(playlist_id: str, track_id: str) -> None:
    def _apply(items: list[dict[str, Any]]) -> None:
        for pl in items:
            if pl["id"] == playlist_id:
                if track_id not in pl["tracks"]:
                    pl["tracks"].append(track_id)

    playlists.mutate(_apply)


def _get_playlist_or_404(playlist_id: str) -> dict[str, Any]:
    pl = playlists.get(playlist_id)
    if not pl:
        raise HTTPException(404, "Playlist não encontrada")
    return pl


def _serialize_playlist(pl: dict[str, Any]) -> dict[str, Any]:
    tracks = []
    for tid in pl["tracks"]:
        t = library.get(tid)
        if t:
            tracks.append(t)
    return {
        "id": pl["id"],
        "name": pl["name"],
        "created_at": pl.get("created_at"),
        "tracks": tracks,
    }


# ---------------- Páginas ----------------

@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/manifest.json")
def manifest() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "manifest.json",
        media_type="application/manifest+json",
    )


@app.get("/sw.js")
def service_worker() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


# ---------------- Busca ----------------

@app.get("/api/search")
def api_search(q: str, limit: int = 50) -> dict[str, Any]:
    if not q.strip():
        raise HTTPException(400, "Digite algo para buscar")
    try:
        results = smart_search.search(q, limit=max(1, min(limit, 50)))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Falha na busca: {exc}") from exc
    return {"query": q, "results": results}


# ---------------- Perfil persistente ----------------

@app.get("/api/profile")
def api_profile() -> dict[str, Any]:
    return profile.get()


@app.put("/api/profile")
def api_update_profile(req: ProfileUpdate) -> dict[str, Any]:
    return profile.update({"display_name": req.display_name.strip()})


# ---------------- Downloads ----------------

@app.post("/api/download")
def api_download(req: DownloadRequest) -> dict[str, Any]:
    if not (req.query or req.url):
        raise HTTPException(400, "Informe uma busca ou uma URL")
    if req.playlist_id:
        _get_playlist_or_404(req.playlist_id)
    job = queue_instance.add(query=req.query, url=req.url, playlist_id=req.playlist_id)
    return job


@app.get("/api/queue")
def api_queue() -> dict[str, Any]:
    return {"jobs": queue_instance.list()}


@app.delete("/api/queue/{job_id}")
def api_cancel(job_id: str) -> dict[str, Any]:
    ok = queue_instance.cancel(job_id)
    if not ok:
        raise HTTPException(404, "Trabalho não encontrado ou já em execução")
    return {"cancelled": True}


# ---------------- Biblioteca ----------------

@app.get("/api/library")
def api_library() -> dict[str, Any]:
    tracks = sorted(library.all(), key=lambda t: t.get("added_at", 0), reverse=True)
    return {"tracks": tracks}


@app.delete("/api/library/{track_id}")
def api_delete_track(track_id: str) -> dict[str, Any]:
    track = library.get(track_id)
    if not track:
        raise HTTPException(404, "Música não encontrada")

    # Remove das playlists
    def _drop(items: list[dict[str, Any]]) -> None:
        for pl in items:
            if track_id in pl["tracks"]:
                pl["tracks"].remove(track_id)

    playlists.mutate(_drop)

    # Apaga o arquivo
    path = DOWNLOADS_DIR / track.get("filename", "")
    if path.name and path.exists():
        path.unlink()
    library.remove(track_id)
    return {"deleted": True}


# ---------------- Playlists ----------------

@app.get("/api/playlists")
def api_playlists() -> dict[str, Any]:
    return {"playlists": [_serialize_playlist(pl) for pl in playlists.all()]}


@app.post("/api/playlists")
def api_create_playlist(req: PlaylistCreate) -> dict[str, Any]:
    name = req.name.strip()
    if not name:
        raise HTTPException(422, "O nome da playlist não pode ficar vazio")
    pl = {
        "id": new_id(),
        "name": name,
        "tracks": [],
        "created_at": now(),
    }
    playlists.upsert(pl)
    return pl


@app.put("/api/playlists/{playlist_id}")
def api_update_playlist(playlist_id: str, req: PlaylistUpdate) -> dict[str, Any]:
    _get_playlist_or_404(playlist_id)
    name = req.name.strip()
    if not name:
        raise HTTPException(422, "O nome da playlist não pode ficar vazio")

    def _rename(items: list[dict[str, Any]]) -> None:
        for pl in items:
            if pl["id"] == playlist_id:
                pl["name"] = name

    playlists.mutate(_rename)
    return _serialize_playlist(_get_playlist_or_404(playlist_id))


@app.delete("/api/playlists/{playlist_id}")
def api_delete_playlist(playlist_id: str) -> dict[str, Any]:
    _get_playlist_or_404(playlist_id)
    playlists.remove(playlist_id)
    return {"deleted": True}


@app.post("/api/playlists/{playlist_id}/tracks")
def api_add_track(playlist_id: str, req: TrackRequest) -> dict[str, Any]:
    _get_playlist_or_404(playlist_id)
    if not library.get(req.track_id):
        raise HTTPException(404, "Música não encontrada na biblioteca")
    add_track_to_playlist(playlist_id, req.track_id)
    return _serialize_playlist(_get_playlist_or_404(playlist_id))


@app.delete("/api/playlists/{playlist_id}/tracks/{track_id}")
def api_remove_track(playlist_id: str, track_id: str) -> dict[str, Any]:
    _get_playlist_or_404(playlist_id)

    def _apply(items: list[dict[str, Any]]) -> None:
        for pl in items:
            if pl["id"] == playlist_id and track_id in pl["tracks"]:
                pl["tracks"].remove(track_id)

    playlists.mutate(_apply)
    return _serialize_playlist(_get_playlist_or_404(playlist_id))


# ---------------- Exportação (pendrive / ZIP) ----------------

import os
import tempfile

# ... (existing imports)

def _make_zip_path(tracks: list[dict[str, Any]]) -> str:
    fd, path = tempfile.mkstemp(suffix=".zip", prefix="musiclist-export-")
    os.close(fd)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for t in tracks:
            fpath = DOWNLOADS_DIR / (t.get("filename") or "")
            if not fpath.name or not fpath.exists():
                continue
            zf.write(fpath, arcname=fpath.name)
    return path


@app.get("/api/export/library")
def api_export_library(background_tasks: BackgroundTasks) -> FileResponse:
    tracks = library.all()
    if not tracks:
        raise HTTPException(404, "Biblioteca vazia")
    path = _make_zip_path(tracks)
    background_tasks.add_task(os.remove, path)
    return FileResponse(
        path,
        media_type="application/zip",
        filename="biblioteca-music-list.zip",
    )


@app.get("/api/export/playlist/{playlist_id}")
def api_export_playlist(playlist_id: str, background_tasks: BackgroundTasks) -> FileResponse:
    pl = _get_playlist_or_404(playlist_id)
    ids = pl.get("tracks", [])
    tracks = [library.get(tid) for tid in ids]
    tracks = [t for t in tracks if t]
    if not tracks:
        raise HTTPException(404, "Playlist vazia")
    path = _make_zip_path(tracks)
    background_tasks.add_task(os.remove, path)
    safe = "".join(c for c in pl["name"] if c.isalnum() or c in " -_").strip() or "playlist"
    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"{safe}.zip",
    )
