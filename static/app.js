/* Music List — lógica do frontend */

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const state = {
  view: "library",          // "library" | id de playlist
  playlists: [],
  library: [],
  profile: { display_name: "" },
  results: [],
  jobs: [],
  knownDone: new Set(),
  repeat: 0,                 // 0 = desligado, 1 = fila, 2 = uma música
  queueHidden: false,
};

const player = {
  list: [],
  index: -1,
};

const audio = $("#audio");

/* ---------------- API ---------------- */

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let msg = `Erro ${res.status}`;
    try {
      const data = await res.json();
      if (data.detail) msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch (_) { /* ignora */ }
    throw new Error(msg);
  }
  return res.status === 204 ? null : res.json();
}

function toast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = "toast" + (isError ? " err" : "");
  el.textContent = msg;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

function fmtDuration(s) {
  if (!s && s !== 0) return "";
  s = Math.round(s);
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}

function thumbFor(id) {
  return `https://i.ytimg.com/vi/${id}/mqdefault.jpg`;
}

/* ---------------- Carregamento ---------------- */

async function loadAll() {
  const [lib, pls, profile] = await Promise.all([
    api("/api/library"),
    api("/api/playlists"),
    api("/api/profile"),
  ]);
  state.library = lib.tracks;
  state.playlists = pls.playlists;
  state.profile = profile;
  renderNav();
  renderView();
  renderProfile();
}

function renderProfile() {
  const name = state.profile.display_name?.trim();
  $("#profileLabel").textContent = name || "Perfil";
  $("#displayName").value = name || "";
}

/* ---------------- Navegação / sidebar ---------------- */

function currentPlaylist() {
  return state.playlists.find((p) => p.id === state.view) || null;
}

function renderNav() {
  $("#libraryCount").textContent = state.library.length;
  $("#navLibrary").classList.toggle("active", state.view === "library");

  const nav = $("#playlistNav");
  nav.innerHTML = "";
  for (const pl of state.playlists) {
    const btn = document.createElement("button");
    btn.className = "nav-item" + (state.view === pl.id ? " active" : "");
    btn.innerHTML = `🎵 <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(pl.name)}</span><span class="count">${pl.tracks.length}</span>`;
    btn.onclick = () => { state.view = pl.id; $("#resultsPanel").hidden = true; renderNav(); renderView(); };
    nav.appendChild(btn);
  }
}

function escapeHtml(text) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" };
  return String(text).replace(/[&<>"']/g, (c) => map[c]);
}

/* ---------------- Lista de músicas da visão atual ---------------- */

function viewTracks() {
  const pl = currentPlaylist();
  if (pl) {
    return pl.tracks
      .map((id) => state.library.find((t) => t.id === id))
      .filter(Boolean);
  }
  return state.library;
}

function renderView() {
  const pl = currentPlaylist();
  $("#viewTitle").textContent = pl ? `🎵 ${pl.name}` : "📚 Biblioteca";
  $("#viewHint").textContent = pl
    ? `${viewTracks().length} música(s) • clique para tocar`
    : `${state.library.length} música(s) baixada(s)`;
  $("#btnDeletePlaylist").hidden = !pl;
  $("#btnRenamePlaylist").hidden = !pl;

  const tracks = viewTracks();
  $("#emptyState").style.display = tracks.length ? "none" : "block";

  const list = $("#trackList");
  list.innerHTML = "";
  tracks.forEach((t, i) => list.appendChild(trackRow(t, i, !!pl)));
}

function trackRow(t, index, inPlaylist) {
  const row = document.createElement("div");
  row.className = "row";
  row.dataset.id = t.id;

  const playingNow = player.list[player.index]?.id === t.id;
  if (playingNow) row.classList.add("playing");

  const plOptions = state.playlists
    .map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`)
    .join("");

  row.innerHTML = `
    <div class="idx">${index + 1}</div>
    <img class="art" src="${thumbFor(t.id)}" alt="" loading="lazy"
         onerror="this.style.visibility='hidden'"/>
    <div class="meta">
      <div class="t">${escapeHtml(t.title)}</div>
      <div class="s">${escapeHtml(t.uploader || "")}${t.bitrate ? ` • ${t.bitrate} kbps` : ""}</div>
    </div>
    <div class="dur">${fmtDuration(t.duration)}</div>
    <div class="acts">
      <button class="icon-btn" data-act="play" title="Tocar">▶</button>
      <button class="icon-btn" data-act="up" title="Subir" ${inPlaylist ? "" : "hidden"}>↑</button>
      <button class="icon-btn" data-act="down" title="Descer" ${inPlaylist ? "" : "hidden"}>↓</button>
      <select class="pl-select" data-act="addpl" title="Adicionar à playlist" ${state.playlists.length ? "" : "hidden"}>
        <option value="">＋ Playlist</option>
        ${plOptions}
      </select>
      <button class="icon-btn del" data-act="${inPlaylist ? "remove" : "delete"}"
              title="${inPlaylist ? "Remover da playlist" : "Excluir arquivo"}">✕</button>
    </div>`;

  row.addEventListener("click", (e) => {
    const actEl = e.target.closest("[data-act]");
    if (actEl) {
      e.stopPropagation();
      handleRowAction(actEl.dataset.act, t, actEl, inPlaylist);
      return;
    }
    playFromList(viewTracks(), index);
  });
  return row;
}

async function handleRowAction(act, track, el, inPlaylist) {
  try {
    if (act === "play") {
      playFromList(viewTracks(), viewTracks().findIndex((t) => t.id === track.id));
    } else if (act === "up" || act === "down") {
      await moveTrack(act === "up" ? -1 : 1, track.id);
    } else if (act === "addpl") {
      const plId = el.value;
      if (!plId) return;
      await api(`/api/playlists/${plId}/tracks`, { method: "POST", body: JSON.stringify({ track_id: track.id }) });
      el.value = "";
      toast("Adicionada à playlist ✓");
      await loadAll();
    } else if (act === "remove") {
      await api(`/api/playlists/${state.view}/tracks/${track.id}`, { method: "DELETE" });
      await loadAll();
    } else if (act === "delete") {
      if (!confirm(`Excluir "${track.title}" da biblioteca?`)) return;
      await api(`/api/library/${track.id}`, { method: "DELETE" });
      toast("Música excluída");
      await loadAll();
    }
  } catch (err) {
    toast(err.message, true);
  }
}

async function moveTrack(delta, trackId) {
  const pl = currentPlaylist();
  if (!pl) return;
  const tracks = viewTracks().map((t) => t.id);
  const i = tracks.indexOf(trackId);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= tracks.length) return;
  [tracks[i], tracks[j]] = [tracks[j], tracks[i]];
  await api(`/api/playlists/${pl.id}/tracks`, { method: "PUT", body: JSON.stringify({ order: tracks }) });
  await loadAll();
}

/* ---------------- Busca ---------------- */

async function doSearch() {
  const q = $("#searchInput").value.trim();
  if (!q) { toast("Digite algo para buscar", true); return; }
  $("#btnSearch").disabled = true;
  try {
    const data = await api(`/api/search?q=${encodeURIComponent(q)}&limit=50`);
    state.results = data.results;
    renderResults(q);
  } catch (err) {
    toast(err.message, true);
  } finally {
    $("#btnSearch").disabled = false;
  }
}

function renderResults(query) {
  const panel = $("#resultsPanel");
  panel.hidden = false;
  $("#resultsHint").textContent =
    state.results.length ? `Melhor correspondência já marcada para "${query}"` : "Nada encontrado";

  const list = $("#resultsList");
  list.innerHTML = "";
  if (!state.results.length) {
    list.innerHTML = `<div class="empty small">Nenhum resultado para "${escapeHtml(query)}".</div>`;
    return;
  }

  state.results.forEach((r) => {
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = `
      <div class="idx">${r.best ? "★" : ""}</div>
      <img class="art" src="${r.thumbnail}" alt="" loading="lazy"/>
      <div class="meta">
        <div class="t">${escapeHtml(r.title)}</div>
        <div class="s">${escapeHtml(r.uploader || "")}</div>
      </div>
      <div class="dur">${r.duration ? fmtDuration(r.duration) : "—"}<br/>
        <span class="result-score ${r.best ? "best" : ""}">${r.best ? "IA: melhor" : `score ${(r.score * 100) | 0}%`}</span>
      </div>
      <div class="acts" style="opacity:1">
        <button class="btn primary small" data-dl="1">⬇ Baixar</button>
      </div>`;
    row.querySelector("[data-dl]").onclick = () => startDownload({ url: r.url, title: r.title });
    list.appendChild(row);
  });
}

/* ---------------- Downloads ---------------- */

async function startDownload({ query = null, url = null, title = null } = {}) {
  const pl = currentPlaylist();
  try {
    await api("/api/download", {
      method: "POST",
      body: JSON.stringify({
        query: url ? null : query,
        url,
        playlist_id: pl ? pl.id : null,
      }),
    });
    toast(`Na fila: ${title || query} ⬇`);
    showQueue(true);
    await pollQueue();
  } catch (err) {
    toast(err.message, true);
  }
}

async function quickDownload() {
  const q = $("#searchInput").value.trim();
  if (!q) { toast("Digite o nome da música", true); return; }
  await startDownload({ query: q, title: q });
  $("#searchInput").value = "";
}

async function saveProfile() {
  const dialog = $("#profileDialog");
  const displayName = $("#displayName").value.trim();
  try {
    state.profile = await api("/api/profile", {
      method: "PUT",
      body: JSON.stringify({ display_name: displayName }),
    });
    renderProfile();
    dialog.close();
    toast("Perfil salvo neste computador ✓");
  } catch (err) { toast(err.message, true); }
}

async function pollQueue() {
  try {
    const data = await api("/api/queue");
    const jobs = data.jobs;
    const hasNewDone = jobs.some(
      (j) => (j.status === "done") && !state.knownDone.has(j.id)
    );
    state.jobs = jobs;
    renderQueue();

    if (hasNewDone) {
      jobs.filter((j) => j.status === "done").forEach((j) => state.knownDone.add(j.id));
      await loadAll();
    } else {
      // atualiza contadores sem re-render pesado
      jobs.filter((j) => j.status === "done").forEach((j) => state.knownDone.add(j.id));
    }
  } catch (_) { /* servidor pode estar reiniciando */ }
}

function renderQueue() {
  const active = state.jobs.filter((j) => ["queued", "searching", "downloading", "converting"].includes(j.status));
  const count = active.length;
  $("#queueCount").textContent = count;
  $("#queuePill").classList.toggle("busy", count > 0);

  const list = $("#queueList");
  if (!state.jobs.length) {
    list.innerHTML = `<div class="empty small">Nada na fila.</div>`;
    return;
  }

  list.innerHTML = "";
  for (const j of state.jobs) {
    const div = document.createElement("div");
    const cls = j.status === "error" ? "error" : j.status === "done" ? "done" : "";
    div.className = `job ${cls}`;
    const pct = Math.max(0, Math.min(100, j.progress || 0));
    const barVisible = ["downloading", "converting", "searching"].includes(j.status);
    div.innerHTML = `
      <div class="job-top">
        <div class="job-title" title="${escapeHtml(j.title || j.query || j.url)}">
          ${escapeHtml(j.title || j.query || j.url || "(busca)")}
        </div>
        ${j.status === "queued" ? '<button class="mini-btn" data-cancel="1" title="Cancelar">✕</button>' : ""}
      </div>
      <div class="job-status">${escapeHtml(j.status_pt || j.status)}${
        j.eta ? ` • ${j.eta}` : ""
      }${j.error ? ` • ${escapeHtml(j.error)}` : ""}</div>
      ${barVisible ? `<div class="bar"><i style="width:${pct}%"></i></div>` : ""}`;
    const cancelBtn = div.querySelector("[data-cancel]");
    if (cancelBtn) {
      cancelBtn.onclick = async () => {
        try { await api(`/api/queue/${j.id}`, { method: "DELETE" }); await pollQueue(); }
        catch (err) { toast(err.message, true); }
      };
    }
    list.appendChild(div);
  }
}

function showQueue(visible) {
  state.queueHidden = !visible;
  $(".layout").classList.toggle("queue-hidden", state.queueHidden);
}

/* ---------------- Playlists ---------------- */

async function savePlaylist() {
  const dialog = $("#playlistDialog");
  const name = $("#playlistName").value.trim();
  if (!name) return;
  const pl = currentPlaylist();
  try {
    if (pl) {
      await api(`/api/playlists/${pl.id}`, { method: "PUT", body: JSON.stringify({ name }) });
      toast("Playlist renomeada ✓");
    } else {
      const created = await api("/api/playlists", { method: "POST", body: JSON.stringify({ name }) });
      state.view = created.id;
      toast(`Playlist "${created.name}" criada ✓`);
    }
    dialog.close();
    await loadAll();
  } catch (err) { toast(err.message, true); }
}

function openPlaylistDialog(rename = false) {
  const pl = currentPlaylist();
  $("#playlistDialogTitle").textContent = rename ? "Renomear playlist" : "Nova playlist";
  $("#playlistName").value = rename && pl ? pl.name : "";
  $("#playlistDialog").showModal();
  $("#playlistName").focus();
}

async function deletePlaylist() {
  const pl = currentPlaylist();
  if (!pl) return;
  if (!confirm(`Excluir a playlist "${pl.name}"? As músicas continuam na biblioteca.`)) return;
  try {
    await api(`/api/playlists/${pl.id}`, { method: "DELETE" });
    state.view = "library";
    await loadAll();
    toast("Playlist excluída");
  } catch (err) { toast(err.message, true); }
}

/* ---------------- Player ---------------- */

function playFromList(list, index) {
  if (!list.length || index < 0 || index >= list.length) return;
  player.list = list;
  player.index = index;
  loadTrack(list[index]);
}

function loadTrack(t) {
  audio.src = t.url;
  audio.play().catch(() => {});
  $("#npTitle").textContent = t.title;
  $("#npArtist").textContent = t.uploader || "";
  const img = $("#npThumb");
  img.style.visibility = "visible";
  img.src = thumbFor(t.id);
  $("#btnPlay").textContent = "⏸";
  renderView();
  updateMediaSession(t);
}

function togglePlay() {
  if (!audio.src) {
    const tracks = viewTracks();
    if (tracks.length) playFromList(tracks, 0);
    return;
  }
  if (audio.paused) { audio.play(); $("#btnPlay").textContent = "⏸"; }
  else { audio.pause(); $("#btnPlay").textContent = "▶"; }
}

function playNext(auto = false) {
  if (!player.list.length) return;
  if (state.repeat === 2 && auto) { audio.currentTime = 0; audio.play(); return; }
  let i = player.index + 1;
  if (i >= player.list.length) {
    if (state.repeat === 1) i = 0;
    else { $("#btnPlay").textContent = "▶"; return; }
  }
  player.index = i;
  loadTrack(player.list[i]);
}

function playPrev() {
  if (!player.list.length) return;
  if (audio.currentTime > 3) { audio.currentTime = 0; return; }
  let i = player.index - 1;
  if (i < 0) i = state.repeat === 1 ? player.list.length - 1 : 0;
  player.index = i;
  loadTrack(player.list[i]);
}

/* ---------------- Media Session (Bluetooth / teclas de mídia) ---------------- */

function updateMediaSession(t) {
  if (!("mediaSession" in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: t.title || "Music List",
      artist: t.uploader || "",
      album: "Music List",
      artwork: [
        { src: thumbFor(t.id), sizes: "96x96", type: "image/jpeg" },
        { src: thumbFor(t.id), sizes: "256x256", type: "image/jpeg" },
        { src: thumbFor(t.id), sizes: "512x512", type: "image/jpeg" },
      ],
    });
  } catch (_) { /* ignora */ }

  try {
    navigator.mediaSession.setActionHandler("play", () => { audio.play(); $("#btnPlay").textContent = "⏸"; });
    navigator.mediaSession.setActionHandler("pause", () => { audio.pause(); $("#btnPlay").textContent = "▶"; });
    navigator.mediaSession.setActionHandler("previoustrack", () => playPrev());
    navigator.mediaSession.setActionHandler("nexttrack", () => playNext());
    navigator.mediaSession.setActionHandler("seekto", (details) => {
      if (details.seekTime != null && audio.duration) {
        audio.currentTime = details.seekTime;
      }
      if (details.fastSeek && "fastSeek" in audio) audio.fastSeek(details.seekTime);
    });
    navigator.mediaSession.setActionHandler("seekbackward", (details) => {
      audio.currentTime = Math.max(0, audio.currentTime - (details.seekOffset || 10));
    });
    navigator.mediaSession.setActionHandler("seekforward", (details) => {
      audio.currentTime = Math.min(audio.duration || 0, audio.currentTime + (details.seekOffset || 10));
    });
    navigator.mediaSession.setActionHandler("stop", () => { audio.pause(); audio.currentTime = 0; $("#btnPlay").textContent = "▶"; });
  } catch (_) { /* ignora */ }
}

function syncMediaSessionState() {
  if (!("mediaSession" in navigator)) return;
  navigator.mediaSession.playbackState = audio.paused ? "paused" : "playing";
  if (audio.duration && !isNaN(audio.duration)) {
    try {
      navigator.mediaSession.setPositionState({
        duration: audio.duration,
        playbackRate: audio.playbackRate,
        position: audio.currentTime,
      });
    } catch (_) { /* ignora */ }
  }
}

/* ---------------- Exportação para pendrive ---------------- */

async function exportCurrentView() {
  const tracks = viewTracks();
  if (!tracks.length) { toast("Nada para exportar", true); return; }

  // Tenta escrever direto numa pasta escolhida (File System Access API)
  if (window.showDirectoryPicker) {
    try {
      const dir = await window.showDirectoryPicker({ mode: "readwrite" });
      toast("Copiando " + tracks.length + " arquivo(s)…");
      let done = 0;
      for (const t of tracks) {
        const resp = await fetch(t.url);
        if (!resp.ok) { toast("Falha ao baixar " + t.title, true); continue; }
        const blob = await resp.blob();
        const handle = await dir.getFileHandle(t.filename, { create: true });
        const writable = await handle.createWritable();
        await writable.write(blob);
        await writable.close();
        done++;
      }
      toast(done + " música(s) exportada(s) para a pasta escolhida ✓");
      return;
    } catch (err) {
      if (err && err.name === "AbortError") { toast("Exportação cancelada"); return; }
      toast("Não foi possível acessar a pasta: " + (err.message || err), true);
    }
  } else {
    toast("Seu navegador não suporta escolher pasta. Baixando os arquivos…", true);
  }

  // Fallback: baixa cada MP3 individualmente (sem compactação)
  toast("Baixando " + tracks.length + " arquivo(s)…");
  for (const t of tracks) {
    const a = document.createElement("a");
    a.href = t.url;
    a.download = t.filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    await new Promise((res) => setTimeout(res, 300));
  }
  toast(tracks.length + " arquivo(s) enviados para download ✓");
}

/* ---------------- Eventos ---------------- */

$("#searchForm").addEventListener("submit", (e) => { e.preventDefault(); doSearch(); });
$("#btnSearch").addEventListener("click", doSearch);
$("#btnDownload").addEventListener("click", quickDownload);
$("#btnCloseResults").addEventListener("click", () => { $("#resultsPanel").hidden = true; });
$("#navLibrary").addEventListener("click", () => { state.view = "library"; $("#resultsPanel").hidden = true; renderNav(); renderView(); });
$("#btnNewPlaylist").addEventListener("click", () => openPlaylistDialog(false));
$("#btnRenamePlaylist").addEventListener("click", () => openPlaylistDialog(true));
$("#btnDeletePlaylist").addEventListener("click", deletePlaylist);
$("#playlistForm").addEventListener("submit", (e) => {
  if (e.submitter?.value === "default") {
    e.preventDefault();
    savePlaylist();
  }
});
$("#btnProfile").addEventListener("click", () => $("#profileDialog").showModal());
$("#btnProfileSave").addEventListener("click", saveProfile);
$("#btnProfileCancel").addEventListener("click", () => $("#profileDialog").close());
$("#btnPlayAll").addEventListener("click", () => playFromList(viewTracks(), 0));
$("#btnExport").addEventListener("click", exportCurrentView);
$("#btnPlay").addEventListener("click", togglePlay);
$("#btnNext").addEventListener("click", () => playNext());
$("#btnPrev").addEventListener("click", playPrev);
$("#queuePill").addEventListener("click", () => showQueue(state.queueHidden));
$("#btnCloseQueue").addEventListener("click", () => showQueue(false));

$("#seek").addEventListener("input", (e) => {
  if (audio.duration) audio.currentTime = (e.target.value / 1000) * audio.duration;
});
$("#volume").addEventListener("input", (e) => { audio.volume = e.target.value / 100; });
audio.volume = 0.85;

audio.addEventListener("timeupdate", () => {
  const d = audio.duration || 0;
  $("#curTime").textContent = fmtDuration(audio.currentTime);
  $("#durTime").textContent = fmtDuration(d);
  if (d) $("#seek").value = (audio.currentTime / d) * 1000;
  syncMediaSessionState();
});
audio.addEventListener("ended", () => playNext(true));
audio.addEventListener("play", () => { $("#btnPlay").textContent = "⏸"; syncMediaSessionState(); });
audio.addEventListener("pause", () => { $("#btnPlay").textContent = "▶"; syncMediaSessionState(); });

$("#repeatLabel").addEventListener("click", () => {
  state.repeat = (state.repeat + 1) % 3;
  const labels = ["🔁 Desligado", "🔁 Fila toda", "🔁 Uma música"];
  $("#repeatLabel").textContent = labels[state.repeat];
  $("#repeatLabel").classList.toggle("on", state.repeat > 0);
});

document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
  if (e.code === "Space") { e.preventDefault(); togglePlay(); }
  if (e.code === "ArrowRight" && e.shiftKey) playNext();
  if (e.code === "ArrowLeft" && e.shiftKey) playPrev();
});

/* ---------------- PWA: Service Worker ---------------- */
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch((err) =>
      console.warn("SW não registrado:", err)
    );
  });
}

/* ---------------- PWA: instalação ---------------- */
let deferredInstall = null;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferredInstall = e;
  const btn = document.getElementById("btnInstall");
  if (btn) btn.hidden = false;
});
document.getElementById("btnInstall").addEventListener("click", async () => {
  if (!deferredInstall) return;
  deferredInstall.prompt();
  await deferredInstall.userChoice;
  deferredInstall = null;
  document.getElementById("btnInstall").hidden = true;
});
window.addEventListener("appinstalled", () => {
  const btn = document.getElementById("btnInstall");
  if (btn) btn.hidden = true;
  toast("App instalado ✓");
});

loadAll()
  .then(pollQueue)
  .catch((err) => toast(err.message, true));

setInterval(pollQueue, 1000);
