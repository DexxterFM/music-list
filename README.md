# Music List — playlist + download de MP3

App local (roda no seu computador) para montar listas de músicas e baixar em
MP3 com a melhor correspondência automática (busca + pontuação inteligente).

## Recursos

- **Busca inteligente**: digite "artista música" e o app escolhe o melhor resultado
  (pontuação por termos, duração típica, popularidade e penalização de covers/karaoke)
- **Download em MP3 320 kbps** (yt-dlp + ffmpeg) com fila, progresso e velocidade
- **Biblioteca** com todas as músicas baixadas
- **Playlists**: criar, renomear é fácil, excluir, reordenar (↑↓), adicionar músicas
- **Player embutido**: tocar, próxima/anterior, busca na barra de tempo, volume, repetir
- Tudo salvo em `data/` (JSON) — funciona offline depois de baixado

## Requisitos

- Python 3.10+
- ffmpeg (embutido em `tools/ffmpeg/`, baixado automaticamente na instalação)

## Instalação

```powershell
pip install -r requirements.txt
```

Se `tools/ffmpeg/ffmpeg.exe` não existir, baixe manualmente
(https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip), extraia e copie
`ffmpeg.exe` e `ffprobe.exe` para `tools\ffmpeg\`.

## Rodar

```powershell
.\run.ps1
```

Ou manualmente:

```powershell
python -m uvicorn app.main:app --port 8890
```

Abra **http://127.0.0.1:8890** no navegador.

## Como usar

1. Crie uma playlist (botão **＋** na lateral) e clique nela
2. Digite a música no topo e clique **⬇ Baixar MP3** — a IA escolhe a melhor versão
   e salva direto na playlist aberta (ou na biblioteca, se nenhuma playlist estiver selecionada)
3. Ou clique **🔍 Buscar** para ver a lista de resultados e escolher manualmente
4. Acompanhe o progresso no painel **Downloads** (canto superior direito)
5. Clique em qualquer música da lista para tocar

## Estrutura

```
music_app/
├── app/
│   ├── main.py          # API FastAPI
│   ├── downloader.py     # fila de downloads (yt-dlp + ffmpeg → mp3 320)
│   ├── smart_search.py   # busca + pontuação da melhor correspondência
│   └── store.py          # persistência JSON (biblioteca/playlists)
├── static/               # frontend (HTML/CSS/JS puro)
├── data/downloads/       # arquivos .mp3
├── data/library.json     # biblioteca
├── data/playlists.json   # playlists
└── tools/ffmpeg/         # ffmpeg.exe + ffprobe.exe
```

## Nota legal

Use para conteúdo que você tem direito de baixar (músicas próprias, Creative Commons,
conteúdo liberado). Respeite os termos das fontes e os direitos autorais.
