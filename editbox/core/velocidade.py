"""Ajuste de velocidade da internet (Configurações, na aba Sobre). Sem interface.

Valores em MB/s (0 = sem limite). Chaves do config.json: velocidade_padrao, velocidade_min, velocidade_max.
- Máximo: yt-dlp --limit-rate e rclone --bwlimit (os dois suportam direto).
- Mínimo: nenhum dos dois tem "velocidade mínima" de verdade. No yt-dlp usamos --throttled-rate: se a velocidade
  cair abaixo do mínimo, ele reinicia o download (o que costuma resolver quando o site estrangula a conexão).
  O rclone não tem equivalente, então o mínimo não se aplica ao Google Drive.
"""

from .config import config

MB = 1024 * 1024


def usar_padrao() -> bool:
    return bool(config.get("velocidade_padrao", True))


def _valor(chave: str) -> float:
    try:
        return max(0.0, float(config.get(chave, 0) or 0))
    except (TypeError, ValueError):
        return 0.0


def maximo() -> float:
    return 0.0 if usar_padrao() else _valor("velocidade_max")


def minimo() -> float:
    return 0.0 if usar_padrao() else _valor("velocidade_min")


def args_ytdlp() -> list[str]:
    args = []
    if (m := maximo()) > 0:
        args += ["--limit-rate", str(max(1, int(m * MB)))]
    if (m := minimo()) > 0:
        args += ["--throttled-rate", str(max(1, int(m * MB)))]
    return args


def args_rclone() -> list[str]:
    if (m := maximo()) > 0:
        return ["--bwlimit", f"{max(1, int(m * 1024))}K"]  # sem sufixo o rclone lê KiB/s
    return []
