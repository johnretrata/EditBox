"""Comandos do ffmpeg (converter e extrair WAV) e leitura do progresso. Sem interface."""

import sys
import re
from pathlib import Path

from .idioma import tr

EXT_VIDEO = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".mts", ".m2ts", ".m4v", ".flv", ".wmv", ".mxf", ".ts")

# Formatos que aceitam H.264 + AAC. Os outros viram .mp4 ao "manter a extensão"
# (o .bat tentava gravar H.264 em .webm, o que falha).
EXT_COMPATIVEIS = (".mp4", ".mov", ".mkv", ".m4v")

ENCODERS = {
    "cpu": tr("CPU (libx264): funciona em qualquer PC"),
    "nvidia": tr("Placa NVIDIA (NVENC): bem mais rápido"),
    "amd": tr("Placa AMD (AMF): bem mais rápido"),
}

_VIDEO = {
    "cpu": ["-c:v", "libx264", "-preset", "fast", "-crf", "18"],
    # -b:v 0: sem isso o NVENC limita a taxa e a qualidade fica abaixo do -cq pedido
    "nvidia": ["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "18", "-b:v", "0"],
    "amd": ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "18"],
}

_BASE = ["-hide_banner", "-nostdin", "-progress", "pipe:1", "-stats_period", "0.5"]


EXT_BRAW = (".braw",)  # Blackmagic RAW: o ffmpeg não lê; só o Converter aceita, via braw-decode


def eh_video(caminho: Path, extras: tuple = ()) -> bool:
    return caminho.suffix.lower() in EXT_VIDEO + tuple(extras)


def eh_braw(caminho: Path) -> bool:
    return caminho.suffix.lower() in EXT_BRAW


def videos_da_pasta(pasta: Path, ignorar: str, extras: tuple = ()) -> list[Path]:
    """Vídeos da pasta (sem entrar em subpastas), pulando a pasta de saída."""
    if pasta.name.upper() == ignorar.upper():
        return []
    return sorted(p for p in pasta.iterdir() if p.is_file() and eh_video(p, extras))


def nome_livre(caminho: Path) -> Path:
    """Não sobrescreve: se já existir, usa 'nome (2).mp4', 'nome (3).mp4'…"""
    if not caminho.exists():
        return caminho
    n = 2
    while (novo := caminho.with_name(f"{caminho.stem} ({n}){caminho.suffix}")).exists():
        n += 1
    return novo


def saida_converter(entrada: Path, manter_extensao: bool) -> Path:
    ext = entrada.suffix.lower() if manter_extensao and entrada.suffix.lower() in EXT_COMPATIVEIS else ".mp4"
    return entrada.parent / "CONVERTIDOS" / (entrada.stem + ext)


def cmd_converter(ffmpeg: str, entrada: Path, saida: Path, encoder: str) -> list[str]:
    cmd = [ffmpeg, *_BASE, "-i", str(entrada), "-map", "0:v:0", "-map", "0:a?", *_VIDEO[encoder],
           "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "320k", "-ar", "48000"]
    if saida.suffix.lower() in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    return cmd + ["-y", str(saida)]


def caminho_para_braw_decode(entrada: Path) -> Path:
    """O braw-decode.exe recebe o caminho na página de código ANSI e o trata como UTF-8: com acento
    (ex.: "ELEIÇÃO") o caminho chega errado e o arquivo não abre. Devolve um caminho só com ASCII para
    o mesmo arquivo: o nome curto 8.3 ou, se o volume não tiver nomes curtos, uma junção (pasta-atalho)
    com nome ASCII na pasta temporária. Sem acento, ou se nada funcionar, devolve o próprio caminho."""
    if sys.platform != "win32" or str(entrada).isascii():
        return entrada
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetShortPathNameW(str(entrada), buf, len(buf))
        if 0 < n < len(buf) and buf.value.isascii():
            return Path(buf.value)
    except Exception:
        pass
    try:
        import hashlib
        import subprocess
        import tempfile
        if entrada.name.isascii():
            pasta = entrada.parent
            junc = Path(tempfile.gettempdir()) / ("editbox_braw_" + hashlib.md5(str(pasta).encode("utf-8")).hexdigest()[:10])
            if str(junc).isascii():
                if not junc.exists():
                    subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(junc), str(pasta)], capture_output=True,
                                   creationflags=0x08000000, timeout=15)
                if (junc / entrada.name).exists():
                    return junc / entrada.name
    except Exception:
        pass
    return entrada


class ComandoBraw(list):
    """Comando do ffmpeg que recebe os quadros do braw-decode pelo pipe (.produtor é o comando do braw-decode)."""

    def __init__(self, cmd, produtor):
        super().__init__(cmd)
        self.produtor = produtor


def cmd_converter_braw(ffmpeg: str, braw_decode: str, entrada: Path, saida: Path, encoder: str,
                       flags_entrada: list[str]) -> ComandoBraw:
    """Vídeo vem do braw-decode (pipe); o áudio o ffmpeg lê direto do .braw."""
    # o braw-decode -f já termina com "-i pipe:0"; garantimos uma só vez
    flags = list(flags_entrada)
    if flags[-2:] == ["-i", "pipe:0"]:
        flags = flags[:-2]
    cmd = [ffmpeg, *_BASE, *flags, "-i", "pipe:0", "-i", str(entrada),
           "-map", "0:v:0", "-map", "1:a?", *_VIDEO[encoder],
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", "-ar", "48000"]
    if saida.suffix.lower() in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    cmd += ["-y", str(saida)]
    return ComandoBraw(cmd, [braw_decode, "-c", "bgra", str(entrada)])


def tentativas_converter(ffmpeg: str, entrada: Path, saida: Path, encoder: str):
    """Lista de (descrição, comando). Se a GPU falhar, a próxima tentativa é a CPU."""
    lista = [(ENCODERS[encoder].split(":")[0], cmd_converter(ffmpeg, entrada, saida, encoder))]
    if encoder != "cpu":
        lista.append(("CPU", cmd_converter(ffmpeg, entrada, saida, "cpu")))
    return lista


def saida_wav(entrada: Path) -> Path:
    return entrada.parent / "WAV" / (entrada.stem + ".wav")


def cmd_wav(ffmpeg: str, entrada: Path, saida: Path, canais: int, faixa: int = 0) -> list[str]:
    # -rf64 auto: WAV normal até 4 GB; acima disso grava RF64 em vez de corromper o arquivo
    return [ffmpeg, *_BASE, "-i", str(entrada), "-map", f"0:a:{faixa}", "-vn",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", str(canais), "-rf64", "auto", "-y", str(saida)]


# ------------------------------------------------------------------ progresso
_DURACAO = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_TEMPO = re.compile(r"^out_time_us=(\d+)")
_VELOC = re.compile(r"^speed=\s*([\d.]+)x")


class LeitorProgresso:
    """Lê a saída do ffmpeg (-progress pipe:1) e calcula a porcentagem."""

    def __init__(self):
        self.duracao = 0.0
        self.percentual = None
        self.velocidade = ""
        self.ultimas = []

    def ler(self, linha: str) -> bool:
        """Retorna True quando o percentual mudou."""
        linha = linha.strip()
        if m := _DURACAO.search(linha):
            if not self.duracao:
                h, mi, s = m.groups()
                self.duracao = int(h) * 3600 + int(mi) * 60 + float(s)
            return False
        if m := _VELOC.match(linha):
            self.velocidade = f"{float(m.group(1)):.1f}x"
            return False
        if m := _TEMPO.match(linha):
            if self.duracao:
                self.percentual = min(100.0, int(m.group(1)) / 1e6 / self.duracao * 100)
                return True
            return False
        if "=" not in linha or " " in linha.split("=", 1)[0]:
            self.ultimas = (self.ultimas + [linha])[-6:]  # guarda as últimas mensagens para mostrar em caso de erro
        return False

    def erro(self) -> str:
        uteis = [l for l in self.ultimas if not l.startswith(("Stream #", "Input #", "Output #", "Metadata", "Duration"))]
        return "\n".join(uteis[-4:]) or tr("O ffmpeg terminou com erro.")
