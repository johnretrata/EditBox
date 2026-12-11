"""Aba Sobre: créditos, apoio (☕ Pix / Ko-fi) e caixa de sugestões que chega no email do autor."""

import platform
from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from .. import (
    APP_IDEALIZADOR, APP_NOME, APP_SLOGAN, APP_VERSAO, EMAIL_SUGESTOES, LINK_GITHUB, LINK_KOFI, LINK_PIX,
)
from ..core.marca import desenhar_icone
from .base import Modulo, cartao
from ..core.idioma import IDIOMA, tr

def tipos():
    return [tr("Sugestão de ferramenta ou melhoria"), tr("Encontrei um problema"), tr("Só queria dizer obrigado")]


ASSUNTOS = ["Sugestão", "Problema", "Obrigado"]  # o email chega para o autor sempre em português


def tem_apoio() -> bool:
    return bool(LINK_PIX or LINK_KOFI)


def abrir(url: str):
    QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii")))


class Sobre(Modulo):
    NOME = tr("Sobre")
    ICONE = "ⓘ"
    DESCRICAO = tr("{app} é gratuito e de código aberto. Ideias e avisos de problema ajudam muito.", app=APP_NOME)

    def montar(self):
        # --- quem fez
        logo = QLabel()
        fator = self.devicePixelRatioF() or 1.0
        pm = desenhar_icone(int(56 * fator))
        pm.setDevicePixelRatio(fator)
        logo.setPixmap(pm)
        info = QLabel(f"<span style='font-size:14pt; font-weight:600'>{APP_NOME}</span> "
                      f"<span style='color:#9aa3b2'>{tr('versão {v}', v=APP_VERSAO)}</span><br>"
                      + tr("{slogan}. Idealizado por <b>{autor}</b>.", slogan=tr(APP_SLOGAN), autor=APP_IDEALIZADOR)
                      + f"<br><a style='color:#6a9dff' href='{LINK_GITHUB}'>{tr('Código no GitHub')}</a> · "
                      + tr("licença MIT"))
        info.setOpenExternalLinks(True)
        topo = QHBoxLayout()
        topo.setSpacing(14)
        topo.addWidget(logo)
        topo.addWidget(info, 1)
        self.layout_raiz.addWidget(cartao(topo))

        # --- apoio
        if tem_apoio():
            texto = QLabel("<b>☕ " + tr("Apoie o projeto") + "</b><br><span style='color:#9aa3b2'>"
                           + tr("O {app} é de graça. Se ele te poupa tempo, um café ajuda a manter as atualizações.",
                                app=APP_NOME) + "</span>")
            texto.setWordWrap(True)
            botoes = QHBoxLayout()
            botoes.addWidget(texto, 1)
            if LINK_PIX:
                b = QPushButton(tr("Pix (LivePix)"))
                b.setToolTip(tr("Para quem está no Brasil. Qualquer valor."))
                b.clicked.connect(lambda: abrir(LINK_PIX))
                botoes.addWidget(b)
            if LINK_KOFI:
                b = QPushButton(tr("Ko-fi (cartão / PayPal)"))
                b.setToolTip(tr("Para quem está fora do Brasil."))
                b.clicked.connect(lambda: abrir(LINK_KOFI))
                botoes.addWidget(b)
            self.layout_raiz.addWidget(cartao(botoes))

        # --- sugestões
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(tipos())
        self.ed_texto = QPlainTextEdit()
        self.ed_texto.setPlaceholderText(tr("Conte a sua ideia ou o que aconteceu. "
                                         "Ex.: “Seria ótimo ter uma aba para comprimir vídeo para WhatsApp.”"))
        self.ed_texto.setMinimumHeight(110)
        self.ed_texto.textChanged.connect(self._atualizar)
        self.ed_contato = QLineEdit()
        self.ed_contato.setPlaceholderText(tr("Seu nome ou @ (opcional)"))
        self.btn_email = QPushButton(tr("Enviar por email"))
        self.btn_email.setObjectName("primario")
        self.btn_email.clicked.connect(self._email)
        self.btn_github = QPushButton(tr("Publicar no GitHub"))
        self.btn_github.setToolTip(tr("Abre uma “issue” no GitHub (precisa de conta). Outras pessoas podem comentar."))
        self.btn_github.clicked.connect(self._github)
        self.btn_copiar = QPushButton(tr("Copiar"))
        self.btn_copiar.setToolTip(tr("Copia o texto, para colar no seu email ou WhatsApp."))
        self.btn_copiar.clicked.connect(self._copiar)
        self.lb_status = QLabel(tr("Chega em <b>{email}</b>. Se o seu programa de email não abrir, "
                                   "use <b>Copiar</b> e mande para esse endereço.", email=EMAIL_SUGESTOES))
        self.lb_status.setObjectName("rotulo")
        self.lb_status.setWordWrap(True)
        self.lb_status.setTextInteractionFlags(Qt.TextSelectableByMouse)

        cab = QHBoxLayout()
        cab.addWidget(QLabel(tr("<b>💡 Sugestões e problemas</b>")))
        cab.addStretch()
        cab.addWidget(self.cb_tipo)
        rod = QHBoxLayout()
        rod.addWidget(self.ed_contato, 1)
        rod.addWidget(self.btn_copiar)
        rod.addWidget(self.btn_github)
        rod.addWidget(self.btn_email)
        col = QVBoxLayout()
        col.setSpacing(8)
        col.addLayout(cab)
        col.addWidget(self.ed_texto, 1)
        col.addLayout(rod)
        col.addWidget(self.lb_status)
        self.layout_raiz.addWidget(cartao(col), 1)
        self._atualizar()

    # ------------------------------------------------------------ envio
    def _atualizar(self):
        tem = bool(self.ed_texto.toPlainText().strip())
        for b in (self.btn_email, self.btn_github, self.btn_copiar):
            b.setEnabled(tem)

    def _assunto(self):
        return f"[{APP_NOME}] {ASSUNTOS[self.cb_tipo.currentIndex()]}"

    def _corpo(self):
        texto = self.ed_texto.toPlainText().strip()
        contato = self.ed_contato.text().strip()
        extra = [f"De: {contato}"] if contato else []
        extra.append(f"{APP_NOME} {APP_VERSAO} · {platform.system()} {platform.release()} · {IDIOMA}")
        return f"{texto}\n\n---\n" + "\n".join(extra)

    def _email(self):
        url = f"mailto:{EMAIL_SUGESTOES}?subject={quote(self._assunto())}&body={quote(self._corpo())}"
        abrir(url)
        self.lb_status.setText(tr("Abrimos o seu programa de email com a mensagem pronta para <b>{email}</b>. "
                                  "É só clicar em Enviar lá. Não abriu? Use <b>Copiar</b>.", email=EMAIL_SUGESTOES))

    def _github(self):
        titulo = self.ed_texto.toPlainText().strip().splitlines()[0][:80]
        rotulo_issue = "bug" if self.cb_tipo.currentIndex() == 1 else "enhancement"
        abrir(f"{LINK_GITHUB}/issues/new?title={quote(titulo)}&body={quote(self._corpo())}&labels={rotulo_issue}")

    def _copiar(self):
        QGuiApplication.clipboard().setText(tr("Para") + f": {EMAIL_SUGESTOES}\n" + tr("Assunto") + f": {self._assunto()}\n\n{self._corpo()}")
        self.lb_status.setText(tr("Copiado! Cole no seu email e mande para <b>{email}</b>.", email=EMAIL_SUGESTOES))
