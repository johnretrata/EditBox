"""Janela de "versão nova disponível" e as buscas em segundo plano (não travam a tela)."""

import os
import subprocess

from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout,
)

from .. import APP_NOME, APP_VERSAO
from ..core import atualizacao
from ..core.idioma import tr
from ..core.ytdlp import texto_tamanho


class BuscaVersao(QThread):
    achou = Signal(object)   # atualizacao.Versao
    falhou = Signal(str)

    def run(self):
        try:
            self.achou.emit(atualizacao.buscar())
        except Exception as e:  # sem internet, GitHub fora, limite da API…
            self.falhou.emit(str(e))


class _BaixaInstalador(QThread):
    progresso = Signal(int)
    tamanho = Signal(str)
    pronto = Signal(str)
    falhou = Signal(str)

    def __init__(self, versao):
        super().__init__()
        self.versao = versao

    def _andamento(self, p, feito=0, total=0):
        self.progresso.emit(p)
        if feito:
            self.tamanho.emit(texto_tamanho(feito, total))

    def run(self):
        try:
            self.pronto.emit(str(atualizacao.baixar_instalador(self.versao, self._andamento)))
        except Exception as e:
            self.falhou.emit(str(e))


class JanelaAtualizacao(QDialog):
    def __init__(self, versao: atualizacao.Versao, parent=None):
        super().__init__(parent)
        self.versao = versao
        self._thread = None
        self.setWindowTitle(tr("Versão nova do {app}", app=APP_NOME))
        self.setMinimumSize(560, 420)

        titulo = QLabel(tr("<b>{app} {nova}</b> está disponível. Você está na {atual}.",
                           app=APP_NOME, nova=versao.numero, atual=APP_VERSAO))
        titulo.setWordWrap(True)
        titulo.setStyleSheet("font-size: 12pt;")
        notas = QTextBrowser()
        notas.setOpenExternalLinks(True)
        notas.setMarkdown(versao.notas or tr("Sem notas para esta versão."))
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setVisible(False)
        self.lb_status = QLabel()
        self.lb_status.setObjectName("rotulo")
        self.lb_status.setWordWrap(True)

        self.btn_agora_nao = QPushButton(tr("Agora não"))
        self.btn_agora_nao.clicked.connect(self.reject)
        self.btn_pagina = QPushButton(tr("Abrir página da versão"))
        self.btn_pagina.clicked.connect(self._abrir_pagina)
        botoes = QHBoxLayout()
        botoes.addStretch()
        botoes.addWidget(self.btn_agora_nao)
        botoes.addWidget(self.btn_pagina)
        if atualizacao.pode_instalar_sozinho(versao):
            self.btn_instalar = QPushButton(tr("Baixar e instalar"))
            self.btn_instalar.setObjectName("primario")
            self.btn_instalar.clicked.connect(self._baixar)
            botoes.addWidget(self.btn_instalar)
            self.lb_status.setText(tr("O instalador atualiza o {app} por cima, sem perder as suas configurações.", app=APP_NOME))
        else:
            self.btn_pagina.setObjectName("primario")
            self.lb_status.setText(tr("Na versão portátil: baixe o .zip novo e descompacte por cima da pasta atual "
                                      "(as configurações e o motor de transcrição continuam)."))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)
        lay.addWidget(titulo)
        lay.addWidget(notas, 1)
        lay.addWidget(self.barra)
        lay.addWidget(self.lb_status)
        lay.addLayout(botoes)

    def _abrir_pagina(self):
        QDesktopServices.openUrl(QUrl(self.versao.pagina))
        self.accept()

    def _baixar(self):
        self.btn_instalar.setEnabled(False)
        self.btn_pagina.setEnabled(False)
        self.barra.setVisible(True)
        self.lb_status.setText(tr("Baixando o instalador…"))
        self._thread = _BaixaInstalador(self.versao)
        self._thread.progresso.connect(self.barra.setValue)
        self._thread.tamanho.connect(lambda t: self.lb_status.setText(tr("Baixando o instalador…") + " " + t))
        self._thread.pronto.connect(self._instalar)
        self._thread.falhou.connect(self._falhou)
        self._thread.start()

    def _falhou(self, erro):
        self.barra.setVisible(False)
        self.btn_instalar.setEnabled(True)
        self.btn_pagina.setEnabled(True)
        self.lb_status.setText(tr("Não deu para baixar ({erro}). Tente de novo ou abra a página da versão.", erro=erro[-200:]))

    def _instalar(self, caminho):
        self.lb_status.setText(tr("Abrindo o instalador. O {app} vai fechar para ser atualizado.", app=APP_NOME))
        try:
            subprocess.Popen([caminho], close_fds=True)
        except OSError:
            os.startfile(caminho)  # type: ignore[attr-defined]  (só no Windows)
        self.accept()
        janela = self.parent().window() if self.parent() else None
        if janela:
            janela.close()   # pergunta antes se tiver algo rodando
        else:
            QApplication.quit()

    def reject(self):
        if self._thread and self._thread.isRunning():
            return  # espera o download terminar ou falhar
        super().reject()
