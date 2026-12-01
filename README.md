# Music List — playlists + download de MP3

App local para montar listas de músicas e baixar em MP3 com busca inteligente
(pontuação automática da melhor correspondência).

## Programa nativo (sem navegador, sem IP)

O app roda como **programa de verdade** — uma janela nativa (pywebview/WebView2),
sem precisar de navegador nem de endereço IP.

### Rodar em desenvolvimento

```powershell
pip install -r requirements.txt
python desktop.py
```

### Gerar o executável portátil (Windows)

```powershell
.\build_windows.ps1
```

Gera `dist\MusicList\MusicList.exe` — um programa standalone que não precisa de
Python nem de nenhuma instalação. Basta dar dois cliques.

## Recursos

- **Busca inteligente**: digite "artista música" e veja até 50 resultados; o app
  escolhe o melhor resultado automaticamente
  (pontuação por termos, duração típica, popularidade e penalização de covers/karaoke)
- **Pesquisa sem download acidental**: Enter e o botão Buscar apenas pesquisam; o
  download só começa pelo botão Baixar MP3 ou por um resultado escolhido.
- **Download em MP3 320 kbps** (yt-dlp + ffmpeg) com fila, progresso e velocidade
- **Biblioteca** com todas as músicas baixadas
- **Playlists**: criar, renomear, excluir, reordenar (↑↓), adicionar músicas
- **Player embutido**: tocar, próxima/anterior, busca na barra de tempo, volume, repetir
- **Bluetooth / teclas de mídia**: fones Bluetooth e teclas de mídia controlam a reprodução
- **Exportar para pendrive**: copia os MP3s individualmente (sem compactação) para a pasta escolhida
- **PWA**: instalável, funciona offline para a interface
- **Perfil local persistente**: o nome do usuário fica salvo em `data/profile.json`
- Tudo salvo em `data/` (JSON) — funciona offline depois de baixado

## Requisitos

- Python 3.10+
- ffmpeg (embutido em `tools/ffmpeg/`, baixado automaticamente na instalação)

## Instalação (desenvolvimento)

```powershell
pip install -r requirements.txt
```

Se `tools/ffmpeg/ffmpeg.exe` não existir, baixe manualmente
(https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip), extraia e copie
`ffmpeg.exe` e `ffprobe.exe` para `tools\ffmpeg\`.

## Estrutura

```
music_app/
├── app/
│   ├── main.py          # API FastAPI
│   ├── downloader.py     # fila de downloads (yt-dlp + ffmpeg → mp3 320)
│   ├── smart_search.py   # busca + pontuação da melhor correspondência
│   └── store.py          # persistência JSON (biblioteca/playlists/perfil)
├── static/               # frontend (HTML/CSS/JS puro) + PWA
├── desktop.py            # janela nativa (pywebview)
├── build_windows.ps1     # gera o .exe portátil
├── data/downloads/       # arquivos .mp3
├── data/library.json     # biblioteca
├── data/playlists.json   # playlists
├── data/profile.json     # perfil local
└── tools/ffmpeg/         # ffmpeg.exe + ffprobe.exe
```

## Nota legal

Use para conteúdo que você tem direito de baixar (músicas próprias, Creative Commons,
conteúdo liberado). Respeite os termos das fontes e os direitos autorais.
