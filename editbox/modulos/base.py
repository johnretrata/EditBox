"""Base de todas as abas do Kit.

Para criar uma aba nova:
  1. Crie um arquivo em editbox/modulos/ com uma classe que herda de Modulo.
  2. Defina NOME, ICONE (nome do desenho em core/icones.py) e DESCRICAO, e monte a tela em montar().
  3. Adicione a classe na lista MODULOS em editbox/modulos/__init__.py.
"""

import urllib.error

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..core import ferramentas
from ..core.icones import desenhar_icone_ferramenta
from ..core.idioma import tr
from ..core.ytdlp import texto_tamanho


class Modulo(QWidget):
    NOME = "Sem nome"
    ICONE = ""  # nome do desenho em core/icones.py
    DESCRICAO = ""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout_raiz = QVBoxLayout(self)
        self.layout_raiz.setContentsMargins(28, 24, 28, 20)
        self.layout_raiz.setSpacing(14)

        titulo = QLabel(self.NOME)
        titulo.setObjectName("titulo")
        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(12)
        if self.ICONE:
            icone = QLabel()
            pm = desenhar_icone_ferramenta(self.ICONE, 96)
            pm.setDevicePixelRatio(3)  # 32 px na tela, nítido até 300% de zoom
            icone.setPixmap(pm)
            cabecalho.addWidget(icone)
        cabecalho.addWidget(titulo, 1)
        sub = QLabel(self.DESCRICAO)
        sub.setObjectName("subtitulo")
        sub.setWordWrap(True)
        self.layout_raiz.addLayout(cabecalho)
        self.layout_raiz.addWidget(sub)

        self.montar()

    def montar(self):
        """Cada aba monta a própria tela aqui."""

    def ocupado(self) -> bool:
        """Retorne True enquanto houver trabalho em andamento (o app pergunta antes de fechar)."""
        return False

    def ao_fechar(self):
        """Chamado quando o app fecha (pare processos aqui)."""


def cartao(*widgets_ou_layouts, horizontal=False) -> QFrame:
    """Caixa com borda arredondada para agrupar controles."""
    frame = QFrame()
    frame.setObjectName("cartao")
    lay = QHBoxLayout(frame) if horizontal else QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)
    for item in widgets_ou_layouts:
        if isinstance(item, QWidget):
            lay.addWidget(item)
        else:
            lay.addLayout(item)
    return frame


def rotulo(texto: str) -> QLabel:
    r = QLabel(texto)
    r.setObjectName("rotulo")
    return r


class _BaixaFerramentas(QThread):
    progresso = Signal(str)
    terminou = Signal(str)  # mensagem de erro, ou "" se deu certo

    def __init__(self, nomes):
        super().__init__()
        self.nomes = nomes

    def run(self):
        try:
            for nome in self.nomes:
                funcao, texto = ferramentas.DOWNLOADS[nome]
                funcao(lambda p, feito=0, total=0, t=texto: self.progresso.emit(
                    tr("Baixando {nome}… {p}%", nome=t, p=p) + (" · " + texto_tamanho(feito, total) if feito else "")))
            self.terminou.emit("")
        except urllib.error.HTTPError as e:
            # 404: o arquivo ainda não foi publicado; não é problema de internet nem de antivírus
            self.terminou.emit("404" if e.code == 404 else str(e))
        except Exception as e:  # rede, antivírus, disco cheio…
            self.terminou.emit(str(e))


class AvisoFerramentas(QFrame):
    """Faixa amarela que aparece quando falta yt-dlp, ffmpeg ou rclone, com botão para baixar.

    Use self.caminhos["ffmpeg"] etc. depois de checar(). O sinal `mudou` avisa quando algo foi baixado.
    """

    mudou = Signal()

    def __init__(self, nomes: list[str], parent=None):
        super().__init__(parent)
        self.nomes = nomes
        self.caminhos = {}
        self.setObjectName("aviso")
        la = QHBoxLayout(self)
        la.setContentsMargins(14, 10, 14, 10)
        self.txt = QLabel()
        self.txt.setWordWrap(True)
        self.btn = QPushButton(tr("Baixar agora"))
        self.btn.setObjectName("primario")
        self.btn.clicked.connect(self._baixar)
        la.addWidget(self.txt, 1)
        la.addWidget(self.btn)
        self.checar()

    def checar(self) -> bool:
        self.caminhos = {n: ferramentas.localizar(n) for n in self.nomes}
        faltam = self.faltando()
        if faltam:
            nomes = tr(" e ").join(faltam)
            if len(faltam) > 1:
                msg = tr("<b>Falta {nomes}.</b> Esta ferramenta precisa deles. Clique em <b>Baixar agora</b> "
                         "(só na primeira vez, nada é instalado no Windows).", nomes=nomes)
            else:
                msg = tr("<b>Falta {nomes}.</b> Esta ferramenta precisa dele. Clique em <b>Baixar agora</b> "
                         "(só na primeira vez, nada é instalado no Windows).", nomes=nomes)
            self.txt.setText(msg)
        self.setVisible(bool(faltam))
        return not faltam

    def faltando(self):
        return [n for n in self.nomes if not self.caminhos.get(n)]

    def _baixar(self):
        self.btn.setEnabled(False)
        self._thread = _BaixaFerramentas(self.faltando())
        self._thread.progresso.connect(self.txt.setText)
        self._thread.terminou.connect(self._pronto)
        self._thread.start()

    def _pronto(self, erro):
        self.btn.setEnabled(True)
        self.checar()
        if erro == "404":
            self.txt.setText(tr("<b>Este componente ainda não está disponível para download.</b> "
                                "Tente de novo numa versão mais nova do EditBox."))
            self.setVisible(True)
        elif erro:
            self.txt.setText(tr("<b>Não deu certo:</b> {erro}<br>Verifique a internet ou o antivírus e tente de novo.", erro=erro))
            self.setVisible(True)
        self.mudou.emit()
