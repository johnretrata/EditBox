"""Aba Converter vídeos: versão visual do Converter_Videos.bat."""

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QVBoxLayout

from ..core.config import config
from ..core.ffmpeg import ENCODERS, saida_converter, tentativas_converter
from .base import rotulo
from .lote import LoteFFmpeg
from ..core.idioma import tr


class ConverterVideos(LoteFFmpeg):
    NOME = tr("Converter vídeos")
    ICONE = "converter"
    DESCRICAO = (tr("Converte para H.264 com frame rate constante (CFR) e áudio AAC 48 kHz: "
                 "o formato que o Premiere e o DaVinci abrem sem travar."))
    SUBPASTA = "CONVERTIDOS"
    VERBO = tr("Converter tudo")
    CHAVE_CONFIG = "converter"

    def montar_opcoes(self, layout):
        self.cb_formato = QComboBox()
        self.cb_formato.addItem(tr("MP4 (recomendado)"), False)
        self.cb_formato.addItem(tr("Manter a extensão (.mov, .mkv…)"), True)
        self.cb_formato.setCurrentIndex(1 if config.get("converter_manter_ext") else 0)
        self.cb_formato.currentIndexChanged.connect(
            lambda: config.set("converter_manter_ext", self.cb_formato.currentData()))
        self.cb_formato.setToolTip(tr("Arquivos .webm, .avi, .mts e outros sempre viram .mp4,\n"
                                   "porque esses formatos não aceitam H.264 + AAC."))

        self.cb_encoder = QComboBox()
        for chave, nome in ENCODERS.items():
            self.cb_encoder.addItem(nome, chave)
        i = self.cb_encoder.findData(config.get("converter_encoder", "cpu"))
        self.cb_encoder.setCurrentIndex(max(i, 0))
        self.cb_encoder.currentIndexChanged.connect(
            lambda: config.set("converter_encoder", self.cb_encoder.currentData()))
        self.cb_encoder.setToolTip(tr("Se a placa de vídeo falhar, o app converte de novo pela CPU, sozinho."))

        for titulo, combo in ((tr("FORMATO DE SAÍDA"), self.cb_formato), (tr("PROCESSADOR"), self.cb_encoder)):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(rotulo(titulo))
            col.addWidget(combo)
            layout.addLayout(col)

    def destino(self, entrada: Path) -> Path:
        return saida_converter(entrada, self.cb_formato.currentData())

    def comandos(self, ffmpeg, entrada, saida):
        return tentativas_converter(ffmpeg, entrada, saida, self.cb_encoder.currentData())
