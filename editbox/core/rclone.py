"""Comandos do rclone para o Google Drive e leitura da saída. Sem interface.

Usa o mesmo remote "gdrive:" e a mesma configuração do Baixar_GDrive.bat:
se você já fez login pelo .bat, o app já entra conectado.
"""

import re
from dataclasses import dataclass

from .idioma import tr
from .velocidade import args_rclone

REMOTE = "gdrive"

_ARQUIVO = re.compile(r"(?:file/d/|[?&]id=)([a-zA-Z0-9_-]{15,})")
_PASTA = re.compile(r"folders/([a-zA-Z0-9_-]{15,})")
_ID_PURO = re.compile(r"^[a-zA-Z0-9_-]{15,}$")


@dataclass
class LinkDrive:
    tipo: str   # "arquivo" ou "pasta"
    id: str


def ler_link(texto: str) -> LinkDrive | None:
    texto = texto.strip().strip('"')
    if m := _PASTA.search(texto):
        return LinkDrive("pasta", m.group(1))
    if m := _ARQUIVO.search(texto):
        return LinkDrive("arquivo", m.group(1))
    if _ID_PURO.match(texto):
        return LinkDrive("pasta", texto)
    return None


def _stats():
    return ["--stats", "1s", "--stats-one-line", "--stats-log-level", "NOTICE"]


def cmd_remotes(rclone):
    return [rclone, "listremotes"]


def cmd_conectar(rclone):
    # drive.readonly: só leitura. O .bat pedia acesso total ao Drive (leitura e escrita), sem precisar.
    return [rclone, "config", "create", REMOTE, "drive", "scope=drive.readonly"]


def cmd_desconectar(rclone):
    return [rclone, "config", "delete", REMOTE]


def cmd_listar(rclone, pasta_id):
    return [rclone, "lsf", f"{REMOTE}:", "--drive-root-folder-id", pasta_id,
            "--format", "ps", "--separator", "\t"]


def cmd_baixar_item(rclone, pasta_id, nome, destino):
    """nome vem do lsf: termina com / quando é subpasta."""
    base = [rclone, "copy", "--drive-root-folder-id", pasta_id, "--transfers", "8", *_stats(), *args_rclone()]
    if nome.endswith("/"):
        sub = nome.rstrip("/")
        return base + [f"{REMOTE}:{sub}", f"{destino}/{sub}"]
    return base + [f"{REMOTE}:{nome}", destino]


def cmd_baixar_arquivo(rclone, arquivo_id, destino):
    return [rclone, "backend", "copyid", f"{REMOTE}:", arquivo_id, destino.rstrip("/\\") + "/", *_stats(), *args_rclone()]


def ler_listagem(saida: str):
    """Linhas 'nome<TAB>tamanho' -> lista de (nome, bytes ou -1 para pasta)."""
    itens = []
    for linha in saida.splitlines():
        if "\t" not in linha:
            continue
        nome, _, tam = linha.rpartition("\t")
        try:
            itens.append((nome, int(tam)))
        except ValueError:
            continue
    return itens


def tamanho_legivel(n: int) -> str:
    if n < 0:
        return tr("pasta")
    for un in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {un}" if un == "B" else f"{n:.1f} {un}"
        n /= 1024
    return f"{n:.1f} TB"


_PCT = re.compile(r"(\d+)%")
_VEL = re.compile(r"([\d.]+\s*[KMGT]?i?B/s)")
_TAM = re.compile(r"([\d.]+\s*[KMGT]?i?B)\s*/\s*([\d.]+\s*[KMGT]?i?B)")
_ETA = re.compile(r"ETA\s+(\S+)")


def ler_stats(linha: str):
    """'… 10.2 MiB / 100 MiB, 10%, 5.0 MiB/s, ETA 18s' -> (10, '5.0 MiB/s', '18s', '10.2 MiB de 100 MiB') ou None."""
    if "NOTICE" not in linha or "%" not in linha:
        return None
    pct = _PCT.search(linha)
    vel = _VEL.search(linha)
    eta = _ETA.search(linha)
    tam = _TAM.search(linha)
    return (int(pct.group(1)) if pct else None,
            vel.group(1) if vel else "",
            eta.group(1).strip(",") if eta and eta.group(1) not in ("-",) else "",
            tr("{a} de {b}", a=tam.group(1), b=tam.group(2)) if tam else "")
