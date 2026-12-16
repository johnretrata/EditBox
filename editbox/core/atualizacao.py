"""Busca de versão nova nas Releases do GitHub. Sem interface.

Usa a API pública (sem login): https://api.github.com/repos/johnretrata/EditBox/releases/latest
Para publicar uma versão nova, basta criar a Release no GitHub com a tag vX.Y.Z e os arquivos
EditBox-X.Y.Z-Instalador.exe e EditBox-X.Y.Z-Portatil.zip (o GERAR_VERSOES.bat já gera com esses nomes).
"""

import json
import re
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .. import APP_NOME, APP_VERSAO, LINK_GITHUB
from .config import config, modo_portatil
from .ferramentas import _baixar

URL_API = LINK_GITHUB.replace("https://github.com/", "https://api.github.com/repos/") + "/releases/latest"


@dataclass
class Versao:
    numero: str           # "0.6.0"
    notas: str            # texto da Release (markdown)
    pagina: str           # página da Release no GitHub
    instalador: str = ""  # link direto do .exe
    portatil: str = ""    # link direto do .zip

    @property
    def mais_nova(self) -> bool:
        return comparar(self.numero) > comparar(APP_VERSAO)


def comparar(versao: str) -> tuple:
    """'v0.10.2' -> (0, 10, 2). Partes que não são número viram 0."""
    partes = re.findall(r"\d+", versao)
    return tuple(int(p) for p in partes[:3]) + (0,) * (3 - len(partes[:3]))


def buscar(timeout=10) -> Versao:
    """Consulta o GitHub. Levanta exceção se não der (sem internet, limite da API…)."""
    req = urllib.request.Request(URL_API, headers={"User-Agent": APP_NOME, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
    v = Versao(numero=dados.get("tag_name", "").lstrip("vV"), notas=dados.get("body") or "",
               pagina=dados.get("html_url") or f"{LINK_GITHUB}/releases/latest")
    for a in dados.get("assets", []):
        nome = a.get("name", "").lower()
        if nome.endswith(".exe") and "instalador" in nome:
            v.instalador = a.get("browser_download_url", "")
        elif nome.endswith(".zip") and "portatil" in nome:
            v.portatil = a.get("browser_download_url", "")
    config.set("atualizacao_ultima_busca", time.time())
    return v


def hora_de_buscar() -> bool:
    """Ao abrir o app: busca sempre (é uma consulta leve), a menos que a pessoa tenha desligado o aviso."""
    return bool(config.get("buscar_atualizacoes", True))


def ja_avisou(numero: str) -> bool:
    """Já mostramos a janela automática dessa versão? (não repetir a cada abertura)"""
    return config.get("atualizacao_avisada", "") == numero


def marcar_avisada(numero: str):
    config.set("atualizacao_avisada", numero)


def pode_instalar_sozinho(v: Versao) -> bool:
    """Só a versão instalada (Windows, .exe, sem portatil.txt) troca a si mesma pelo instalador."""
    return bool(v.instalador) and sys.platform == "win32" and getattr(sys, "frozen", False) and not modo_portatil()


def baixar_instalador(v: Versao, progresso=None) -> Path:
    destino = Path(tempfile.gettempdir()) / f"{APP_NOME}-{v.numero}-Instalador.exe"
    temp = destino.with_suffix(".part")
    _baixar(v.instalador, temp, progresso)
    temp.replace(destino)
    return destino
