"""Idioma da interface (Português, English ou Español).

Os textos ficam escritos em português no código, dentro de tr("..."). Em inglês, tr() procura a tradução
em traducoes.py. Para traduzir um texto novo: envolva em tr() e coloque as versões em traducoes.EN e traducoes.ES.
Trocar o idioma reinicia o app (os textos são montados quando cada aba abre).
"""

import locale
import os
import sys

from .config import config
from .traducoes import EN, ES

IDIOMAS_APP = {"pt": "Português", "en": "English", "es": "Español"}
_DICIONARIOS = {"en": EN, "es": ES}


def _do_sistema() -> str:
    try:
        if sys.platform == "win32":
            import ctypes
            nome = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        else:
            nome = locale.getlocale()[0] or os.environ.get("LANG", "")
    except Exception:
        nome = ""
    nome = (nome or "pt").lower()
    return "pt" if nome.startswith("pt") else "es" if nome.startswith("es") else "en"


IDIOMA = config.get("idioma") or _do_sistema()
if IDIOMA not in IDIOMAS_APP:
    IDIOMA = "pt"

faltando = set()  # textos sem tradução (para quem desenvolve conferir)


def tr(texto: str, **valores) -> str:
    if IDIOMA in _DICIONARIOS:
        traduzido = _DICIONARIOS[IDIOMA].get(texto)
        if traduzido is None:
            faltando.add(texto)
            traduzido = texto
        texto = traduzido
    return texto.format(**valores) if valores else texto


def trocar_idioma(novo: str):
    config.set("idioma", novo)
