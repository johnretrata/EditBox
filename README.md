<p align="center">
  <img src="assets/icone.png" width="128" alt="EditBox">
</p>

<h1 align="center">EditBox</h1>

<p align="center">
  Ferramentas para editores de vídeo, com interface visual.<br>
  <em>Tools for video editors, with a friendly interface.</em><br><br>
  Idealizado por / Created by <a href="https://github.com/johnretrata"><b>@johnretrata</b></a>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Baixar / Download</b></a>
</p>

<p align="center"><img src="docs/baixar-video.png" width="820" alt="EditBox"></p>

---

## 🇧🇷 Português

O EditBox junta, num só programa, as tarefas repetitivas de quem edita vídeo:

| Aba | O que faz |
|---|---|
| **Baixar vídeo** | Baixa do YouTube, Instagram, TikTok e outros, já em H.264/MP4 pronto para o Premiere. Fila com vários links, corte de trecho, 1080p/720p ou só o áudio em WAV. |
| **Converter vídeos** | Converte para H.264 com frame rate constante (CFR) e AAC 48 kHz, o formato que o Premiere e o DaVinci abrem sem travar. CPU, NVIDIA ou AMD, voltando para a CPU sozinho se a placa falhar. |
| **Extrair WAV** | Áudio em WAV 48 kHz / 16-bit, estéreo ou mono, escolhendo a faixa de áudio. |
| **Google Drive** | Baixa um arquivo ou escolhe o que baixar de uma pasta do Drive. Pede só permissão de leitura. |
| **Transcrever** | Transforma a fala de vídeos e áudios em texto com o Whisper (faster-whisper): legenda **SRT para o Premiere**, texto com tempos, palavra por palavra e projeto do **LosslessCut** (.llc). Aceita links também. Usa a placa NVIDIA se tiver e volta para a CPU sozinho se ela falhar. O motor é instalado com um clique só por quem for usar. |

Nas abas Converter, Extrair WAV e Transcrever, é só arrastar vídeos ou pastas para a janela. O app está em **português, inglês e espanhol** (escolha no canto de baixo do menu) e avisa quando sai versão nova.

Ideias e problemas: use a aba **Sobre** do app (chega por email) ou abra uma [issue](../../issues).

### Instalar

Na página de [Releases](../../releases/latest), baixe um dos dois:

- **`EditBox-x.y.z-Instalador.exe`**: instala como qualquer programa, com atalhos no Menu Iniciar e na Área de Trabalho.
- **`EditBox-x.y.z-Portatil.zip`**: descompacte em qualquer pasta (até num pendrive) e abra o `EditBox.exe`.

Na primeira vez que uma aba precisar, o app oferece baixar o **yt-dlp**, o **ffmpeg** ou o **rclone** com um clique. Nada é instalado no Windows.

> O Windows pode mostrar "O Windows protegeu o computador", porque o programa ainda não tem assinatura digital paga. Clique em **Mais informações** e depois em **Executar assim mesmo**.

### Rodar pelo código

Windows 10/11: baixe o código e dê dois cliques em `INICIAR.bat`. Ele baixa um Python portátil dentro da pasta e abre o app. Para gerar o instalador e o .zip, rode `GERAR_VERSOES.bat`. Mais detalhes no [LEIA-ME.md](LEIA-ME.md).

---

## 🇺🇸 English

EditBox brings a video editor's repetitive chores together in one app:

| Tab | What it does |
|---|---|
| **Download video** | Downloads from YouTube, Instagram, TikTok and more as Premiere-ready H.264/MP4. Queue several links, cut a section, cap at 1080p/720p, or grab audio only as WAV. |
| **Convert videos** | Converts to H.264 with constant frame rate (CFR) and 48 kHz AAC, so Premiere and DaVinci play it smoothly. CPU, NVIDIA or AMD encoding, falling back to CPU automatically if the GPU fails. |
| **Extract WAV** | 48 kHz / 16-bit WAV audio, stereo or mono, with audio-track selection. |
| **Google Drive** | Downloads a file, or lets you pick what to download from a Drive folder. Read-only access. |
| **Transcribe** | Speech-to-text with Whisper (faster-whisper): **SRT subtitles for Premiere**, timestamped text, word-level timings and a **LosslessCut** project (.llc). Works with links too. Uses an NVIDIA GPU when available and falls back to CPU if it fails. The engine is a one-click, on-demand install. |

Drag and drop videos or folders onto the Convert, Extract WAV and Transcribe tabs.

Ideas or bugs: use the app's **Sobre** (About) tab, which sends an email, or open an [issue](../../issues).

The interface is available in **English**, Portuguese and Spanish (language picker at the bottom of the sidebar). It also lets you know when a new version is out. Translations live in `editbox/core/traducoes.py`; new languages are welcome.

### Install

From the [Releases](../../releases/latest) page, download either:

- **`EditBox-x.y.z-Instalador.exe`**: a regular installer with Start Menu and Desktop shortcuts.
- **`EditBox-x.y.z-Portatil.zip`**: unzip anywhere (even a USB stick) and run `EditBox.exe`.

The first time a tab needs **yt-dlp**, **ffmpeg** or **rclone**, the app offers a one-click download. Nothing is installed system-wide.

> Windows SmartScreen may warn about an unrecognized app because the program isn't code-signed yet. Click **More info**, then **Run anyway**.

### Run from source

On Windows 10/11, download the code and double-click `INICIAR.bat`. It fetches a portable Python into the folder and starts the app. Run `GERAR_VERSOES.bat` to build the installer and the portable zip.

### Add a tool (tab)

Each tab is a file in `editbox/modulos/`. Subclass `Modulo` (or `LoteFFmpeg` for ffmpeg-based batch tools), then register it in `editbox/modulos/__init__.py`. See [LEIA-ME.md](LEIA-ME.md) for the layout.

---

## Créditos / Credits

Idealizado por / Created by **[@johnretrata](https://github.com/johnretrata)**.

Built with [PySide6 (Qt)](https://www.qt.io/qt-for-python) (LGPLv3). Uses, downloaded on demand and not bundled: [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), [FFmpeg](https://ffmpeg.org) ([gyan.dev](https://www.gyan.dev/ffmpeg/builds/) builds, GPL) [rclone](https://rclone.org) (MIT) and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) with OpenAI Whisper models (MIT).

Licença / License: [MIT](LICENSE).
