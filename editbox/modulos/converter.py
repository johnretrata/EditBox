"""Aba Converter vídeos: versão visual do Converter_Videos.bat."""

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QPushButton, QVBoxLayout

URL_BLACKMAGIC_RAW = "https://www.blackmagicdesign.com/developer/products/braw/sdk-and-software"

from ..core.config import config
import subprocess

from ..core.ferramentas import localizar_braw_decode, sem_janela
from ..core.ffmpeg import (ENCODERS, caminho_para_braw_decode, EXT_BRAW, cmd_converter_braw, eh_braw, saida_converter,
                           tentativas_converter)
from .base import AvisoFerramentas, rotulo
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
    EXT_EXTRA = EXT_BRAW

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
        if eh_braw(entrada):
            bd = localizar_braw_decode()
            ent_bd = caminho_para_braw_decode(entrada)  # o braw-decode não lê caminhos com acento
            flags = self._flags_braw(bd, ent_bd)
            # GPU falhou → tenta a CPU, como nos outros formatos
            encs = [self.cb_encoder.currentData()] + (["cpu"] if self.cb_encoder.currentData() != "cpu" else [])
            res = [(ENCODERS[e].split(":")[0], cmd_converter_braw(ffmpeg, str(bd), entrada, saida, e, flags))
                   for e in encs]
            for _, c in res:
                c.produtor[-1] = str(ent_bd)
            return res
        return tentativas_converter(ffmpeg, entrada, saida, self.cb_encoder.currentData())

    def adicionar(self, caminhos):
        super().adicionar(caminhos)
        if not any(eh_braw(t.entrada) for t in self.tabela.itens):
            return
        # .braw na fila: sempre oferece o botão que abre a página oficial da Blackmagic
        # (o que exige cadastro/licença da Blackmagic não é baixado pelo app)
        if not hasattr(self, "btn_leitor_braw"):
            self.btn_leitor_braw = QPushButton(tr("Baixar leitor da Blackmagic"))
            self.btn_leitor_braw.setToolTip(tr("Abre a página oficial da Blackmagic (Blackmagic RAW Player / SDK). "
                                               "Instale o Blackmagic RAW Player se o .braw não abrir."))
            self.btn_leitor_braw.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(URL_BLACKMAGIC_RAW)))
            self.layout_raiz.insertWidget(1, self.btn_leitor_braw)
        self.btn_leitor_braw.show()
        # sem braw-decode: mostra também a faixa amarela com o botão "Baixar agora"
        if not localizar_braw_decode():
            if not hasattr(self, "aviso_braw"):
                self.aviso_braw = AvisoFerramentas(["braw-decode"])
                self.layout_raiz.insertWidget(1, self.aviso_braw)
            self.aviso_braw.checar()

    def verificar(self, entrada: Path):
        if eh_braw(entrada) and not localizar_braw_decode():
            return tr("Arquivos .braw (Blackmagic RAW) precisam do braw-decode. Clique em \"Baixar agora\" "
                      "na faixa amarela no alto da aba e depois em Converter tudo de novo.")
        return None

    def _flags_braw(self, braw_decode, entrada):
        detalhe = ""
        ok = False
        try:
            r = subprocess.run([str(braw_decode), "-c", "bgra", "-f", str(entrada)], capture_output=True,
                               text=True, errors="replace", creationflags=sem_janela(), timeout=60)
            ok = r.returncode == 0 and bool(r.stdout.strip())
            if not ok:
                cod = r.returncode & 0xFFFFFFFF
                saida = (r.stderr or r.stdout or "").strip()[-600:] or "(sem mensagem)"
                detalhe = f"código de saída {r.returncode} (0x{cod:08X})\n{saida}"
        except subprocess.TimeoutExpired:
            detalhe = "o braw-decode não respondeu em 60 s"
        except (OSError, subprocess.SubprocessError) as e:
            detalhe = f"{type(e).__name__}: {e}"
        if not ok:
            msg = tr("O braw-decode não conseguiu abrir o arquivo. Instale o Blackmagic RAW Player "
                     "(botão \"Baixar leitor da Blackmagic\") e tente de novo.")
            raise RuntimeError(f"{msg}\n\nDetalhes técnicos (braw-decode):\n{detalhe}\n{braw_decode}\n{entrada}")
        return r.stdout.split()
