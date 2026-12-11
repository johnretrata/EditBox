"""Lista das abas do app. A ordem aqui é a ordem no menu lateral.

Para adicionar uma ferramenta nova, crie o arquivo dela nesta pasta e coloque a classe na lista.
"""

from .baixar_video import BaixarVideo
from .converter import ConverterVideos
from .extrair_wav import ExtrairWav
from .google_drive import GoogleDrive
from .sobre import Sobre
from .transcrever import Transcrever

MODULOS = [
    BaixarVideo,
    ConverterVideos,
    ExtrairWav,
    GoogleDrive,
    Transcrever,
    Sobre,
]
