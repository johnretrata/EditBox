r"""Localiza e baixa as ferramentas externas (yt-dlp, ffmpeg, rclone).

Ordem de busca de cada ferramenta:
  1. a pasta "ferramentas" (dentro do app no modo portátil; em %LOCALAPPDATA%\EditBox quando instalado)
  2. a própria pasta do app
  3. só no modo portátil: a pasta de cima (onde ficam os .bat antigos com yt-dlp.exe e ffmpeg.exe)
  4. o PATH do Windows
Se não achar, o app oferece baixar para a pasta "ferramentas".
"""

import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from .config import modo_portatil, pasta_app, pasta_dados

EXT = ".exe" if sys.platform == "win32" else ""
PASTA_FERRAMENTAS = pasta_dados() / "ferramentas"

URL_YTDLP = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
URL_FFMPEG = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
# braw-decode.exe (+ DLLs) compilado uma vez com o SDK da Blackmagic e publicado numa Release do EditBox
URL_BRAWDECODE = "https://github.com/johnretrata/EditBox/releases/download/ferramentas/braw-decode-win64.zip"
URL_RCLONE = "https://downloads.rclone.org/rclone-current-windows-amd64.zip"


def localizar(nome: str) -> Path | None:
    arquivo = nome + EXT
    pastas = [PASTA_FERRAMENTAS, pasta_app()]
    if modo_portatil():
        pastas.append(pasta_app().parent)  # onde ficam os .bat antigos
    for pasta in pastas:
        caminho = pasta / arquivo
        if caminho.is_file():
            return caminho
    achado = shutil.which(nome)
    return Path(achado) if achado else None


def _baixar(url: str, destino: Path, progresso=None):
    req = urllib.request.Request(url, headers={"User-Agent": "EditBox"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(destino, "wb") as saida:
        total = int(resp.headers.get("Content-Length") or 0)
        feito = 0
        while bloco := resp.read(256 * 1024):
            saida.write(bloco)
            feito += len(bloco)
            if progresso:
                progresso(int(feito * 100 / total) if total else 0, feito, total)


def baixar_ytdlp(progresso=None) -> Path:
    PASTA_FERRAMENTAS.mkdir(parents=True, exist_ok=True)
    destino = PASTA_FERRAMENTAS / "yt-dlp.exe"
    temp = destino.with_suffix(".part")
    _baixar(URL_YTDLP, temp, progresso)
    os.replace(temp, destino)
    return destino


def _baixar_zip(url: str, quero: tuple[str, ...] | None, progresso=None):
    """quero=None extrai todos os arquivos do zip (sem subpastas)."""
    PASTA_FERRAMENTAS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = Path(tmp) / "pacote.zip"
        _baixar(url, zip_path, progresso)
        with zipfile.ZipFile(zip_path) as z:
            for membro in z.namelist():
                nome = membro.rsplit("/", 1)[-1]
                if nome and (quero is None or nome in quero):
                    with z.open(membro) as origem, open(PASTA_FERRAMENTAS / nome, "wb") as saida:
                        shutil.copyfileobj(origem, saida)


def baixar_ffmpeg(progresso=None) -> Path:
    """Baixa o pacote essentials do gyan.dev e guarda ffmpeg.exe e ffprobe.exe."""
    _baixar_zip(URL_FFMPEG, ("ffmpeg.exe", "ffprobe.exe"), progresso)
    return PASTA_FERRAMENTAS / "ffmpeg.exe"


def baixar_rclone(progresso=None) -> Path:
    """Baixa o rclone oficial (versão portátil, sem winget e sem instalar nada)."""
    _baixar_zip(URL_RCLONE, ("rclone.exe",), progresso)
    return PASTA_FERRAMENTAS / "rclone.exe"


def baixar_braw_decode(progresso=None) -> Path:
    """Baixa o braw-decode já compilado (com as DLLs ao lado)."""
    _baixar_zip(URL_BRAWDECODE, None, progresso)
    return PASTA_FERRAMENTAS / "braw-decode.exe"


# nome da ferramenta -> (função que baixa, texto para o usuário)
DOWNLOADS = {
    "yt-dlp": (baixar_ytdlp, "yt-dlp"),
    "ffmpeg": (baixar_ffmpeg, "ffmpeg (~80 MB)"),
    "rclone": (baixar_rclone, "rclone (~25 MB)"),
    "braw-decode": (baixar_braw_decode, "braw-decode (leitor de .braw)"),
}


def localizar_braw_decode() -> Path | None:
    """braw-decode (não baixa sozinho: precisa ser compilado com o SDK da Blackmagic)."""
    return localizar("braw-decode")


def sem_janela() -> int:
    """Flag para os processos externos não abrirem janela preta no Windows."""
    return 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
