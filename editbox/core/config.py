r"""Configurações do app e onde ficam os arquivos dele.

Dois jeitos de rodar:
  - PORTÁTIL (pelo INICIAR.bat, ou o .exe com um arquivo "portatil.txt" ao lado):
    tudo fica na própria pasta (config.json, ferramentas/, EXPORT/).
  - INSTALADO (pelo instalador, em Arquivos de Programas, que é só leitura):
    config e ferramentas vão para %LOCALAPPDATA%\EditBox e os vídeos para Vídeos\EditBox.
"""

import json
import os
import sys
from pathlib import Path

from .. import APP_NOME


def pasta_app() -> Path:
    """Pasta onde o programa está (funciona como .py e como .exe do PyInstaller)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def modo_portatil() -> bool:
    if not getattr(sys, "frozen", False):
        return True  # rodando pelo INICIAR.bat
    return (pasta_app() / "portatil.txt").exists()


def pasta_dados() -> Path:
    if modo_portatil():
        return pasta_app()
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    pasta = base / APP_NOME
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def pasta_saida_padrao() -> Path:
    if modo_portatil():
        return pasta_app() / "EXPORT"
    return Path.home() / "Videos" / APP_NOME


ARQUIVO = pasta_dados() / "config.json"

PADROES = {
    "pasta_saida": str(pasta_saida_padrao()),
    "abrir_pasta_ao_terminar": True,
}


class Config:
    def __init__(self):
        self._dados = dict(PADROES)
        try:
            self._dados.update(json.loads(ARQUIVO.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def get(self, chave, padrao=None):
        return self._dados.get(chave, PADROES.get(chave, padrao))

    def set(self, chave, valor):
        self._dados[chave] = valor
        try:
            ARQUIVO.write_text(json.dumps(self._dados, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


config = Config()
