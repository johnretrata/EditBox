"""Monta os comandos do yt-dlp e lê a saída dele. Sem interface: fácil de testar e de atualizar."""

import re
from dataclasses import dataclass

from .idioma import tr
from .velocidade import args_ytdlp

QUALIDADES = {
    "melhor": tr("Melhor qualidade em H.264 (Premiere)"),
    "1080": tr("Até 1080p em H.264"),
    "720": tr("Até 720p em H.264"),
    "wav": tr("Só o áudio (WAV 48 kHz)"),
}

_TEMPO = re.compile(r"^\d+(:\d{1,2}){0,2}(\.\d+)?$")


def tempo_valido(texto: str) -> bool:
    """Aceita 90, 01:30, 1:15:00 ou vazio."""
    texto = texto.strip()
    return not texto or bool(_TEMPO.match(texto))


def em_segundos(texto: str) -> float:
    total = 0.0
    for parte in texto.strip().split(":"):
        total = total * 60 + float(parte)
    return total


def _rotulo_tempo(texto: str) -> str:
    s = int(em_segundos(texto))
    h, resto = divmod(s, 3600)
    m, s = divmod(resto, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m:02d}m{s:02d}s"


def corrigir_link(link: str) -> str:
    link = link.strip().strip('"')
    if link.startswith("ttps://"):  # mesmo conserto do .bat: colou sem o "h"
        link = "h" + link
    return link


def parece_link(texto: str) -> bool:
    return bool(re.match(r"^h?ttps?://\S+$", texto.strip()))


@dataclass
class Pedido:
    link: str
    inicio: str = ""
    fim: str = ""
    qualidade: str = "melhor"

    @property
    def tem_corte(self) -> bool:
        return bool(self.inicio.strip() or self.fim.strip())

    def descricao_corte(self) -> str:
        if not self.tem_corte:
            return tr("Inteiro")
        return f"{self.inicio.strip() or tr('início')} → {self.fim.strip() or tr('fim')}"


def montar_comando(pedido: Pedido, ytdlp: str, pasta_saida: str, ffmpeg: str | None = None) -> list[str]:
    args = [
        ytdlp,
        "--no-playlist",          # link de vídeo dentro de playlist baixa só o vídeo
        "--newline",
        "--progress",
        "--encoding", "utf-8",
        "--windows-filenames",
        "-P", pasta_saida,
        "--print", "before_dl:KITTITULO %(title)s",
        "--print", "after_move:KITARQUIVO %(filepath)s",
        "--progress-template",
        "download:KITPROG %(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(info.filesize)s|%(info.filesize_approx)s",
    ]
    if ffmpeg:
        args += ["--ffmpeg-location", ffmpeg]
    args += args_ytdlp()

    sufixo = ""
    if pedido.tem_corte:
        ini = pedido.inicio.strip() or "0"
        fim = pedido.fim.strip() or "inf"
        args += ["--download-sections", f"*{ini}-{fim}", "--force-keyframes-at-cuts"]
        # O .bat usava só " [cut]": dois cortes do mesmo vídeo se sobrescreviam.
        rot_ini = _rotulo_tempo(ini)
        rot_fim = "fim" if fim == "inf" else _rotulo_tempo(fim)
        sufixo = f" [corte {rot_ini}-{rot_fim}]"

    if pedido.qualidade == "wav":
        args += ["-f", "ba/b", "-x", "--audio-format", "wav",
                 "--postprocessor-args", "ExtractAudio:-ar 48000"]
    else:
        res = "" if pedido.qualidade == "melhor" else f":{pedido.qualidade}"
        args += ["-S", f"vcodec:h264,res{res},acodec:m4a", "--recode-video", "mp4",
                 "--postprocessor-args", "ffmpeg:-loglevel error"]

    args += ["-o", f"%(title).100s [%(id)s]{sufixo}.%(ext)s", "--", pedido.link]
    return args


def comando_para_transcrever(link: str, ytdlp: str, pasta_saida: str, ffmpeg: str | None = None) -> list[str]:
    """Baixa o vídeo em até 720p para transcrever (e para o LosslessCut abrir junto com o .llc).

    O nome final vem do próprio yt-dlp (--print after_move:filepath), então não depende de adivinhar
    como o título foi limpo (o problema do TRANSCREVER.BAT). Sem recodificar: o LosslessCut e o Whisper
    leem qualquer formato, então juntar em MP4 basta e é bem mais rápido.
    """
    args = [
        ytdlp, "--no-playlist", "--newline", "--progress", "--encoding", "utf-8", "--windows-filenames",
        "-P", pasta_saida,
        "--print", "before_dl:KITTITULO %(title)s",
        "--print", "after_move:KITARQUIVO %(filepath)s",
        "--progress-template",
        "download:KITPROG %(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(info.filesize)s|%(info.filesize_approx)s",
        "-S", "vcodec:h264,res:720,acodec:m4a", "--merge-output-format", "mp4",
    ]
    if ffmpeg:
        args += ["--ffmpeg-location", ffmpeg]
    args += args_ytdlp()
    return args + ["-o", "%(title).100s [%(id)s].%(ext)s", "--", link]


def tamanho_legivel(n: float) -> str:
    for un in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {un}" if un == "B" else f"{n:.1f} {un}"
        n /= 1024
    return f"{n:.1f} TB"


def texto_tamanho(baixado: float | None, total: float | None, estimado: bool = False) -> str:
    """'54.0 MB de 120.0 MB' (com '~' no total se for estimado; só o baixado se o total não existir)."""
    if not total:
        return tr("{a} baixados", a=tamanho_legivel(baixado)) if baixado else ""
    til = "~" if estimado else ""
    if baixado is None:
        return til + tamanho_legivel(total)
    return tr("{a} de {b}", a=tamanho_legivel(baixado), b=til + tamanho_legivel(total))


@dataclass
class Evento:
    tipo: str          # "titulo", "progresso", "arquivo", "erro", "fase", "texto"
    valor: str = ""
    percentual: float | None = None
    velocidade: str = ""
    restante: str = ""
    baixado: float | None = None
    total: float | None = None
    estimado: bool = False   # True quando o total é uma estimativa (mostrado com '~')


def partes_status(ev: "Evento") -> list[str]:
    """Pedaços do status de um download: porcentagem, tamanho, velocidade e tempo restante."""
    partes = []
    if ev.percentual is not None:
        partes.append(f"{ev.percentual:.0f}%")
    if tam := texto_tamanho(ev.baixado, ev.total, ev.estimado):
        partes.append(tam)
    if ev.velocidade:
        partes.append(ev.velocidade)
    if ev.restante:
        partes.append(tr("falta {tempo}", tempo=ev.restante))
    return partes


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def ler_linha(linha: str) -> Evento:
    linha = _ANSI.sub("", linha).strip()
    if linha.startswith("KITTITULO "):
        return Evento("titulo", linha[10:])
    if linha.startswith("KITARQUIVO "):
        return Evento("arquivo", linha[11:])
    if linha.startswith("KITPROG "):
        pct, _, resto = linha[8:].partition("|")
        vel, _, resto = resto.partition("|")
        eta, _, resto = resto.partition("|")
        campos = resto.split("|")
        num = lambda t: float(t) if re.fullmatch(r"\d+(\.\d+)?", t.strip()) else None
        baixado = num(campos[0]) if len(campos) > 0 else None
        campo = lambda i: num(campos[i]) if len(campos) > i else None
        estimado = False
        total = campo(1)                       # tamanho exato
        if not total:
            total, estimado = campo(2) or campo(4), True   # estimado pelo yt-dlp / tamanho aproximado do formato
        if not total:
            total, estimado = campo(3), False  # tamanho informado pelo site
        try:
            valor = float(pct.strip().rstrip("%"))
        except ValueError:
            valor = None
        if not total and baixado and valor and valor >= 1:   # sem tamanho nenhum: estima pela porcentagem
            total, estimado = baixado * 100 / valor, True
        limpa = lambda s: "" if s.strip() in ("NA", "N/A", "Unknown", "") else s.strip()
        return Evento("progresso", percentual=valor, velocidade=limpa(vel), restante=limpa(eta), baixado=baixado, total=total, estimado=estimado)
    if linha.startswith("ERROR:"):
        return Evento("erro", linha[6:].strip())
    if linha.startswith(("[VideoConvertor]", "[ExtractAudio]", "[Merger]", "[FixupM3u8]")):
        return Evento("fase", tr("Convertendo…"))
    return Evento("texto", linha)
