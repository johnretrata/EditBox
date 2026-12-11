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

TIPOS = ["Sugestão de ferramenta ou melhoria", "Encontrei um problema", "Só queria dizer obrigado"]


def tem_apoio() -> bool:
    return bool(LINK_PIX or LINK_KOFI)


def abrir(url: str):
    QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii")))


class Sobre(Modulo):
    NOME = "Sobre"
    ICONE = "ⓘ"
    DESCRICAO = f"{APP_NOME} é gratuito e de código aberto. Ideias e avisos de problema ajudam muito."

    def montar(self):
        # --- quem fez
        logo = QLabel()
        fator = self.devicePixelRatioF() or 1.0
        pm = desenhar_icone(int(56 * fator))
        pm.setDevicePixelRatio(fator)
        logo.setPixmap(pm)
        info = QLabel(f"<span style='font-size:14pt; font-weight:600'>{APP_NOME}</span> "
                      f"<span style='color:#9aa3b2'>versão {APP_VERSAO}</span><br>"
                      f"{APP_SLOGAN}. Idealizado por <b>{APP_IDEALIZADOR}</b>.<br>"
                      f"<a style='color:#6a9dff' href='{LINK_GITHUB}'>Código no GitHub</a> · licença MIT")
        info.setOpenExternalLinks(True)
        topo = QHBoxLayout()
        topo.setSpacing(14)
        topo.addWidget(logo)
        topo.addWidget(info, 1)
        self.layout_raiz.addWidget(cartao(topo))

        # --- apoio
        if tem_apoio():
            texto = QLabel("<b>☕ Apoie o projeto</b><br>"
                           f"<span style='color:#9aa3b2'>O {APP_NOME} é de graça. Se ele te poupa tempo, "
                           "um café ajuda a manter as atualizações.</span>")
            texto.setWordWrap(True)
            botoes = QHBoxLayout()
            botoes.addWidget(texto, 1)
            if LINK_PIX:
                b = QPushButton("Pix (LivePix)")
                b.setToolTip("Para quem está no Brasil. Qualquer valor.")
                b.clicked.connect(lambda: abrir(LINK_PIX))
                botoes.addWidget(b)
            if LINK_KOFI:
                b = QPushButton("Ko-fi (cartão / PayPal)")
                b.setToolTip("Para quem está fora do Brasil.")
                b.clicked.connect(lambda: abrir(LINK_KOFI))
                botoes.addWidget(b)
            self.layout_raiz.addWidget(cartao(botoes))

        # --- sugestões
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(TIPOS)
        self.ed_texto = QPlainTextEdit()
        self.ed_texto.setPlaceholderText("Conte a sua ideia ou o que aconteceu. "
                                         "Ex.: “Seria ótimo ter uma aba para comprimir vídeo para WhatsApp.”")
        self.ed_texto.setMinimumHeight(110)
        self.ed_texto.textChanged.connect(self._atualizar)
        self.ed_contato = QLineEdit()
        self.ed_contato.setPlaceholderText("Seu nome ou @ (opcional)")
        self.btn_email = QPushButton("Enviar por email")
        self.btn_email.setObjectName("primario")
        self.btn_email.clicked.connect(self._email)
        self.btn_github = QPushButton("Publicar no GitHub")
        self.btn_github.setToolTip("Abre uma “issue” no GitHub (precisa de conta). Outras pessoas podem comentar.")
        self.btn_github.clicked.connect(self._github)
        self.btn_copiar = QPushButton("Copiar")
        self.btn_copiar.setToolTip("Copia o texto, para colar no seu email ou WhatsApp.")
        self.btn_copiar.clicked.connect(self._copiar)
        self.lb_status = QLabel(f"Chega em <b>{EMAIL_SUGESTOES}</b>. Se o seu programa de email não abrir, "
                                "use <b>Copiar</b> e mande para esse endereço.")
        self.lb_status.setObjectName("rotulo")
        self.lb_status.setWordWrap(True)
        self.lb_status.setTextInteractionFlags(Qt.TextSelectableByMouse)

        cab = QHBoxLayout()
        cab.addWidget(QLabel("<b>💡 Sugestões e problemas</b>"))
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
        tipo = self.cb_tipo.currentText().split(" ")[0]
        return f"[{APP_NOME}] {tipo}"

    def _corpo(self):
        texto = self.ed_texto.toPlainText().strip()
        contato = self.ed_contato.text().strip()
        extra = [f"De: {contato}"] if contato else []
        extra.append(f"{APP_NOME} {APP_VERSAO} · {platform.system()} {platform.release()}")
        return f"{texto}\n\n---\n" + "\n".join(extra)

    def _email(self):
        url = f"mailto:{EMAIL_SUGESTOES}?subject={quote(self._assunto())}&body={quote(self._corpo())}"
        abrir(url)
        self.lb_status.setText(f"Abrimos o seu programa de email com a mensagem pronta para <b>{EMAIL_SUGESTOES}</b>. "
                               "É só clicar em Enviar lá. Não abriu? Use <b>Copiar</b>.")

    def _github(self):
        titulo = self.ed_texto.toPlainText().strip().splitlines()[0][:80]
        rotulo_issue = "bug" if self.cb_tipo.currentIndex() == 1 else "enhancement"
        abrir(f"{LINK_GITHUB}/issues/new?title={quote(titulo)}&body={quote(self._corpo())}&labels={rotulo_issue}")

    def _copiar(self):
        QGuiApplication.clipboard().setText(f"Para: {EMAIL_SUGESTOES}\nAssunto: {self._assunto()}\n\n{self._corpo()}")
        self.lb_status.setText(f"Copiado! Cole no seu email e mande para <b>{EMAIL_SUGESTOES}</b>.")
