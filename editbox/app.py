"""Janela principal: menu lateral com as abas e a área da aba escolhida."""

import sys
import time

from PySide6.QtCore import QElapsedTimer, QProcess, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
    QStackedWidget,
    QSplashScreen, QVBoxLayout, QWidget,
)

from . import APP_IDEALIZADOR, APP_NOME, APP_VERSAO
from .core import atualizacao
from .core.icones import icone_ferramenta
from .core.idioma import IDIOMA, IDIOMAS_APP, tr, trocar_idioma
from .core.marca import desenhar_icone, icone_app, tela_abertura
from .core.tema import QSS
from .modulos import MODULOS
from .modulos.atualizar import BuscaVersao, JanelaAtualizacao
from .modulos.sobre import Sobre, tem_apoio


def _como_administrador() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class JanelaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NOME}  ·  " + tr("por {autor}", autor=APP_IDEALIZADOR))
        if _como_administrador():
            # o Windows não deixa arrastar arquivos de um Explorer comum para um programa elevado
            self.setWindowTitle(self.windowTitle() + "  ·  " + tr("ADMINISTRADOR: arrastar arquivos não funciona; feche e abra de novo pelo atalho").replace("\n", " "))
        self.setWindowIcon(icone_app())
        self.resize(1100, 700)
        self.setMinimumSize(860, 560)

        raiz = QWidget()
        raiz.setObjectName("raiz")
        lay = QHBoxLayout(raiz)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        lateral = QWidget()
        lateral.setFixedWidth(210)
        ll = QVBoxLayout(lateral)
        ll.setContentsMargins(0, 16, 0, 0)
        ll.setSpacing(0)
        marca = QWidget()
        lm = QHBoxLayout(marca)
        lm.setContentsMargins(14, 0, 12, 14)
        lm.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(_nitido(desenhar_icone, 30, self))
        nome = QLabel(APP_NOME)
        nome.setObjectName("marca")
        lm.addWidget(logo)
        lm.addWidget(nome, 1)
        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.menu.setIconSize(QSize(22, 22))
        assinatura = QLabel(tr("idealizado por") + f"<br><b>{APP_IDEALIZADOR}</b>")
        assinatura.setObjectName("assinatura")
        versao = QLabel(tr("versão {v}", v=APP_VERSAO))
        versao.setObjectName("versao")
        self.btn_apoie = QPushButton("☕  " + tr("Apoie o projeto"))
        self.btn_apoie.setObjectName("apoie")
        self.btn_apoie.setCursor(Qt.PointingHandCursor)
        self.btn_apoie.setToolTip(tr("Pix ou Ko-fi, e um espaço para mandar sugestões"))
        self.btn_apoie.clicked.connect(lambda: self.menu.setCurrentRow(MODULOS.index(Sobre)))
        self.btn_apoie.setVisible(tem_apoio())
        self.btn_nova = QPushButton()
        self.btn_nova.setObjectName("novaversao")
        self.btn_nova.setCursor(Qt.PointingHandCursor)
        self.btn_nova.setVisible(False)
        self.btn_nova.clicked.connect(self._mostrar_versao_nova)
        self.versao_nova = None
        lateral.setStyleSheet("background: #1f232b;")
        ll.addWidget(marca)
        ll.addWidget(self.menu, 1)
        ll.addWidget(assinatura)
        ll.addWidget(self.btn_nova)
        ll.addWidget(self.btn_apoie)
        self.cb_idioma = QComboBox()
        self.cb_idioma.setObjectName("idioma")
        for chave, nome_idioma in IDIOMAS_APP.items():
            self.cb_idioma.addItem(f"🌐  {nome_idioma}", chave)
        self.cb_idioma.setCurrentIndex(self.cb_idioma.findData(IDIOMA))
        self.cb_idioma.setToolTip("Idioma · Language · Idioma")
        largura = max(self.cb_idioma.fontMetrics().horizontalAdvance(self.cb_idioma.itemText(i))
                      for i in range(self.cb_idioma.count()))
        self.cb_idioma.setMinimumWidth(largura + 22)
        self.cb_idioma.currentIndexChanged.connect(self._trocar_idioma)
        rodape = QHBoxLayout()
        rodape.setContentsMargins(0, 0, 10, 6)
        rodape.addWidget(versao, 1)
        rodape.addWidget(self.cb_idioma)
        ll.addLayout(rodape)

        self.paginas = QStackedWidget()
        self.modulos = []
        for classe in MODULOS:
            pagina = classe()
            self.modulos.append(pagina)
            self.paginas.addWidget(pagina)
            QListWidgetItem(icone_ferramenta(classe.ICONE), "  " + classe.NOME, self.menu)

        self.menu.currentRowChanged.connect(self.paginas.setCurrentIndex)
        self.menu.setCurrentRow(0)

        lay.addWidget(lateral)
        lay.addWidget(self.paginas, 1)
        self.setCentralWidget(raiz)

        # Busca versão nova em segundo plano ao abrir (dá para desligar na aba Sobre); falhas de rede passam em silêncio
        self._busca = None
        if atualizacao.hora_de_buscar():
            QTimer.singleShot(1500, self._iniciar_busca)

    def _iniciar_busca(self):
        self._busca = BuscaVersao()
        self._busca.achou.connect(self._achou_versao)
        self._busca.start()

    def _achou_versao(self, versao):
        if not versao.mais_nova:
            return
        self.versao_nova = versao
        self.btn_nova.setText("⬆  " + tr("Versão {v} disponível", v=versao.numero))
        self.btn_nova.setVisible(True)
        # mostra a janela sozinha uma vez por versão (depois fica o botão no menu)
        if not atualizacao.ja_avisou(versao.numero) and not any(m.ocupado() for m in self.modulos):
            atualizacao.marcar_avisada(versao.numero)
            self._mostrar_versao_nova()

    def _mostrar_versao_nova(self):
        if self.versao_nova:
            JanelaAtualizacao(self.versao_nova, self).exec()

    def closeEvent(self, evento):
        if any(m.ocupado() for m in self.modulos):
            r = QMessageBox.question(self, tr("Trabalho em andamento"),
                                     tr("Ainda tem coisa rodando (download, conversão ou transcrição). Fechar mesmo assim?"))
            if r != QMessageBox.Yes:
                evento.ignore()
                return
        for m in self.modulos:
            m.ao_fechar()
        if self._busca and self._busca.isRunning():
            self._busca.wait(3000)
        evento.accept()


    def _trocar_idioma(self):
        novo = self.cb_idioma.currentData()
        if novo == IDIOMA:
            return
        trocar_idioma(novo)
        if any(m.ocupado() for m in self.modulos):
            QMessageBox.information(self, "EditBox", tr("O idioma muda na próxima vez que você abrir o app."))
            return
        # reabre o app já no idioma novo
        args = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
        QProcess.startDetached(sys.executable, args)
        self.close()


def _nitido(desenho, lado, widget):
    """Desenha na resolução real da tela (fica nítido em telas com zoom de 125%, 150%…)."""
    fator = widget.devicePixelRatioF() if widget else 1.0
    pm = desenho(int(lado * fator))
    pm.setDevicePixelRatio(fator)
    return pm


def main():
    if sys.platform == "win32":
        # faz o Windows mostrar o ícone do app na barra de tarefas (e não o do Python)
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"johnretrata.{APP_NOME}")
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NOME)
    app.setWindowIcon(icone_app())
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)

    fator = app.primaryScreen().devicePixelRatio()
    arte = tela_abertura(fator)
    arte.setDevicePixelRatio(fator)
    abertura = QSplashScreen(arte, Qt.WindowStaysOnTopHint)
    abertura.setAttribute(Qt.WA_TranslucentBackground)
    abertura.show()
    app.processEvents()
    relogio = QElapsedTimer()
    relogio.start()

    janela = JanelaPrincipal()
    while relogio.elapsed() < 1200:  # tempo mínimo para a tela de abertura não piscar
        app.processEvents()
        time.sleep(0.02)
    janela.show()
    abertura.finish(janela)
    sys.exit(app.exec())
