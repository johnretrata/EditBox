"""Aba Extrair WAV: versão visual do Extrair_WAV.bat."""

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QVBoxLayout

from ..core.config import config
from ..core.ffmpeg import cmd_wav, saida_wav
from .base import rotulo
from .lote import LoteFFmpeg


class ExtrairWav(LoteFFmpeg):
    NOME = "Extrair WAV"
    ICONE = "♪"
    DESCRICAO = "Extrai o áudio em WAV 48 kHz / 16-bit, pronto para edição, mixagem ou transcrição (Whisper)."
    SUBPASTA = "WAV"
    VERBO = "Extrair áudio"
    CHAVE_CONFIG = "wav"

    def montar_opcoes(self, layout):
        self.cb_canais = QComboBox()
        self.cb_canais.addItem("Estéreo (2 canais): padrão para edição", 2)
        self.cb_canais.addItem("Mono (1 canal): mais leve, bom para voz e transcrição", 1)
        self.cb_canais.setCurrentIndex(1 if config.get("wav_canais") == 1 else 0)
        self.cb_canais.currentIndexChanged.connect(lambda: config.set("wav_canais", self.cb_canais.currentData()))

        self.cb_faixa = QComboBox()
        for n in range(4):
            self.cb_faixa.addItem(f"Faixa {n + 1}" + (" (padrão)" if n == 0 else ""), n)
        self.cb_faixa.setToolTip("Vídeos de câmera ou do OBS podem ter mais de uma faixa de áudio\n"
                                 "(ex.: microfone e som do jogo separados).")

        for titulo, combo in (("CANAIS", self.cb_canais), ("FAIXA DE ÁUDIO", self.cb_faixa)):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(rotulo(titulo))
            col.addWidget(combo)
            layout.addLayout(col)

    def destino(self, entrada: Path) -> Path:
        return saida_wav(entrada)

    def comandos(self, ffmpeg, entrada, saida):
        return [("WAV", cmd_wav(ffmpeg, entrada, saida, self.cb_canais.currentData(), self.cb_faixa.currentData()))]
