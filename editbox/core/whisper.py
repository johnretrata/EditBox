r"""Motor de transcrição (Whisper): instalar sob demanda, montar o comando e ler a saída. Sem interface.

O faster-whisper é pesado (e com placa NVIDIA, mais ~1,3 GB de bibliotecas CUDA), então ele não vai
dentro do instalador do EditBox. Na primeira vez, a aba Transcrever oferece instalar o motor:
um Python portátil próprio em <dados>\motor_whisper\python com o faster-whisper. Os modelos ficam em
<dados>\motor_whisper\modelos. Apagar a pasta motor_whisper desinstala tudo.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from .config import pasta_dados
from .ferramentas import _baixar, sem_janela
from .idioma import tr
from .ytdlp import texto_tamanho

PASTA_MOTOR = pasta_dados() / "motor_whisper"
PASTA_PYTHON = PASTA_MOTOR / "python"
PASTA_MODELOS = PASTA_MOTOR / "modelos"
MARCA_PRONTO = PASTA_MOTOR / "pronto.txt"

URL_PYTHON = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
URL_GET_PIP = "https://bootstrap.pypa.io/get-pip.py"
PACOTES = ["faster-whisper>=1.1,<2"]
PACOTES_NVIDIA = ["nvidia-cublas-cu12==12.*", "nvidia-cudnn-cu12==9.*"]

MODELOS = {
    "small": tr("Leve (small): muito rápido · ~470 MB"),
    "turbo": tr("Médio (turbo): rápido e preciso · ~1,6 GB"),
    "large-v3": tr("Pesado (large-v3): máxima precisão · ~3 GB"),
}
MODELO_PADRAO = "turbo"

IDIOMAS = {
    "auto": tr("Detectar sozinho"),
    "pt": tr("Português"),
    "en": tr("Inglês"),
    "es": tr("Espanhol"),
    "fr": tr("Francês"),
    "it": tr("Italiano"),
    "de": tr("Alemão"),
    "ja": tr("Japonês"),
}

FORMATOS = {
    "srt": (tr("Legenda SRT"), tr("Para importar no Premiere (Arquivo › Importar) ou no DaVinci.")),
    "txt": (tr("Texto com tempos"), tr("NOME_TRANSCRICAO.txt: uma frase por linha com [início --> fim].")),
    "palavras": (tr("Palavra por palavra"), tr("NOME_PALAVRAS.txt: o tempo de cada palavra.")),
    "llc": ("LosslessCut (.llc)", tr("Abre o vídeo no LosslessCut já cortado nos trechos de fala.")),
}
FORMATOS_PADRAO = ["srt", "txt", "palavras", "llc"]

EXT_MIDIA = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mts", ".m2ts", ".flv", ".wmv", ".mxf", ".ts",
             ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma")


def eh_midia(caminho: Path) -> bool:
    return caminho.suffix.lower() in EXT_MIDIA


def midias_da_pasta(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.iterdir() if p.is_file() and eh_midia(p))


# ------------------------------------------------------------------ o motor
def python_motor() -> Path:
    if sys.platform == "win32":
        return PASTA_PYTHON / "python.exe"
    return PASTA_PYTHON / "bin" / "python"


def motor_pronto() -> bool:
    return MARCA_PRONTO.is_file() and python_motor().is_file()


def script_motor() -> Path:
    """whisper_motor.py vai junto com o app (no .exe, o GERAR_VERSOES.bat copia ele para _internal)."""
    return Path(__file__).resolve().with_name("whisper_motor.py")


def tem_nvidia() -> bool:
    if shutil.which("nvidia-smi"):
        return True
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    return Path(windir, "System32", "nvidia-smi.exe").is_file()


def tamanho_estimado() -> str:
    return tr("~350 MB, mais ~1,3 GB para a placa NVIDIA") if tem_nvidia() else "~350 MB"


def _rodar(cmd, aviso, etapa):
    """Roda um comando mostrando a última linha da saída. Erro vira exceção com as últimas linhas."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PIP_DISABLE_PIP_VERSION_CHECK="1")
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=sem_janela(), env=env, text=True, encoding="utf-8", errors="replace")
    ultimas = []
    for linha in p.stdout:
        linha = linha.strip()
        if not linha:
            continue
        ultimas = (ultimas + [linha])[-8:]
        aviso(f"{etapa} {linha[:110]}")
    if p.wait() != 0:
        raise RuntimeError("\n".join(ultimas[-4:]) or tr("{etapa} falhou", etapa=etapa))


def _configurar_pth():
    """O Python 'embeddable' ignora site-packages até a gente liberar no arquivo ._pth."""
    for pth in PASTA_PYTHON.glob("python*._pth"):
        zip_std = pth.stem + ".zip"
        pth.write_text("\n".join([zip_std, ".", "Lib", r"Lib\site-packages", "import site"]) + "\n", encoding="ascii")


def instalar_motor(aviso=lambda texto: None):
    """Baixa e prepara o motor. Pode ser chamado de novo para consertar uma instalação quebrada."""
    PASTA_MOTOR.mkdir(parents=True, exist_ok=True)
    MARCA_PRONTO.unlink(missing_ok=True)
    if PASTA_PYTHON.exists():
        shutil.rmtree(PASTA_PYTHON, ignore_errors=True)

    if sys.platform == "win32":
        zip_py = PASTA_MOTOR / "python.zip"
        _baixar(URL_PYTHON, zip_py, lambda p, feito=0, total=0: aviso(
            tr("[1/4] Baixando o Python do motor… {p}%", p=p) + (" · " + texto_tamanho(feito, total) if feito else "")))
        with zipfile.ZipFile(zip_py) as z:
            z.extractall(PASTA_PYTHON)
        zip_py.unlink(missing_ok=True)
        _configurar_pth()
        get_pip = PASTA_MOTOR / "get-pip.py"
        _baixar(URL_GET_PIP, get_pip)
        _rodar([str(python_motor()), str(get_pip), "--no-warn-script-location"], aviso, tr("[2/4] Preparando o pip…"))
        get_pip.unlink(missing_ok=True)
    else:
        # Linux/macOS (para quem desenvolve): um venv com o Python que está rodando o app
        _rodar([sys.executable, "-m", "venv", str(PASTA_PYTHON)], aviso, tr("[2/4] Criando ambiente…"))

    pip = [str(python_motor()), "-m", "pip", "install", "--upgrade", "--no-warn-script-location"]
    _rodar(pip + PACOTES, aviso, tr("[3/4] Instalando o faster-whisper…"))
    if tem_nvidia():
        _rodar(pip + PACOTES_NVIDIA, aviso, tr("[4/4] Placa NVIDIA: instalando CUDA (demora)…"))

    aviso(tr("Conferindo a instalação…"))
    _rodar([str(python_motor()), "-c", "import faster_whisper"], aviso, tr("Conferindo…"))
    MARCA_PRONTO.write_text("ok\n", encoding="utf-8")


# ------------------------------------------------------------- transcrição
def montar_comando(midia: Path, pasta_saida: Path, modelo: str, idioma: str, formatos: list[str],
                   dispositivo: str = "auto") -> list[str]:
    return [
        str(python_motor()), "-u", str(script_motor()), str(midia),
        "--saida", str(pasta_saida),
        "--nome", midia.stem,
        "--modelo", modelo,
        "--idioma", idioma,
        "--formatos", ",".join(formatos),
        "--dispositivo", dispositivo,
        "--modelos", str(PASTA_MODELOS),
    ]


_TQDM = re.compile(r"(\d{1,3})%\|")
_TQDM_TAM = re.compile(r"\|\s*([\d.]+\s?[kKMGT]?B?)/([\d.]+\s?[kKMGT]?B?)\s*\[")


def ler_linha(linha: str) -> dict:
    """Linha do motor -> evento. {"t": "texto"} para o que não é do protocolo."""
    linha = linha.strip()
    if linha.startswith("EBX "):
        try:
            return json.loads(linha[4:])
        except ValueError:
            pass
    m = _TQDM.search(linha)  # barra de download do modelo (huggingface)
    if m:
        t = _TQDM_TAM.search(linha)  # "1.2G/2.9G": quanto já veio e o total
        tam = tr("{a} de {b}", a=t.group(1).strip(), b=t.group(2).strip()) if t else ""
        return {"t": "download", "v": int(m.group(1)), "tam": tam}
    return {"t": "texto", "v": linha}


def formatar_tempo(seg: float) -> str:
    seg = int(seg)
    h, resto = divmod(seg, 3600)
    m, s = divmod(resto, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
