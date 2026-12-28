"""Aba Sobre: créditos, apoio (☕ Pix / Ko-fi) e caixa de sugestões que chega no email do autor."""

import platform
from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from .. import (
    APP_IDEALIZADOR, APP_NOME, APP_SLOGAN, APP_VERSAO, EMAIL_SUGESTOES, LINK_GITHUB, LINK_KOFI, LINK_PIX,
)
from ..core.config import config
from ..core.idioma import IDIOMA, tr
from ..core.marca import desenhar_icone
from .atualizar import BuscaVersao, JanelaAtualizacao
from .base import Modulo, cartao


def tipos():
    return [tr("Sugestão de ferramenta ou melhoria"), tr("Encontrei um problema"), tr("Só queria dizer obrigado")]


ASSUNTOS = ["Sugestão", "Problema", "Obrigado"]  # o email chega para o autor sempre em português


def tem_apoio() -> bool:
    return bool(LINK_PIX or LINK_KOFI)


def abrir(url: str):
    QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii")))


class Sobre(Modulo):
    NOME = tr("Sobre")
    ICONE = "sobre"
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

        # --- atualizações
        self._busca = None
        self.btn_atualizar = QPushButton(tr("Buscar atualizações"))
        self.btn_atualizar.clicked.connect(self.buscar_atualizacao)
        self.lb_atualizacao = QLabel()
        self.lb_atualizacao.setObjectName("rotulo")
        self.ck_avisar = QCheckBox(tr("Avisar quando sair versão nova"))
        self.ck_avisar.setChecked(bool(config.get("buscar_atualizacoes", True)))
        self.ck_avisar.toggled.connect(lambda v: config.set("buscar_atualizacoes", v))
        col_atu = QVBoxLayout()
        col_atu.setSpacing(6)
        col_atu.addWidget(self.btn_atualizar)
        col_atu.addWidget(self.lb_atualizacao)
        col_atu.addWidget(self.ck_avisar)
        topo.addLayout(col_atu)
        self.layout_raiz.addWidget(cartao(topo))

        self.layout_raiz.addWidget(cartao(self._configuracoes()))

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

    # ----------------------------------------------------- configurações
    def _configuracoes(self):
        # ao clicar no X
        self.cb_fechar = QComboBox()
        for chave, texto in (("perguntar", tr("Perguntar sempre")), ("bandeja", tr("Minimizar para a bandeja")),
                             ("sair", tr("Fechar o programa"))):
            self.cb_fechar.addItem(texto, chave)
        self.cb_fechar.setCurrentIndex(max(0, self.cb_fechar.findData(config.get("fechar_acao", "perguntar"))))
        self.cb_fechar.currentIndexChanged.connect(lambda _: config.set("fechar_acao", self.cb_fechar.currentData()))
        linha_fechar = QHBoxLayout()
        linha_fechar.addWidget(QLabel(tr("Ao clicar no X da janela:")))
        linha_fechar.addWidget(self.cb_fechar)
        linha_fechar.addStretch()

        # velocidade da internet
        def caixa(chave):
            sp = QDoubleSpinBox()
            sp.setRange(0, 1000)
            sp.setDecimals(1)
            sp.setSingleStep(0.5)
            sp.setSuffix(" MB/s")
            sp.setSpecialValueText(tr("sem limite"))
            sp.setValue(float(config.get(chave, 0) or 0))
            sp.valueChanged.connect(lambda v: config.set(chave, float(v)))
            return sp
        self.sp_min, self.sp_max = caixa("velocidade_min"), caixa("velocidade_max")
        self.ck_vel_padrao = QCheckBox(tr("Usar o padrão do programa (sem limite)"))
        self.ck_vel_padrao.setChecked(bool(config.get("velocidade_padrao", True)))
        self.ck_vel_padrao.toggled.connect(self._velocidade_padrao)
        self.ck_vel_padrao.toggled.connect(lambda v: config.set("velocidade_padrao", v))
        self.sp_min.setToolTip(tr("Se a velocidade cair abaixo disso, o download é reiniciado (só no Baixar vídeo e no Transcrever)."))
        self.sp_max.setToolTip(tr("O download nunca passa dessa velocidade (vídeos e Google Drive)."))
        linha_vel = QHBoxLayout()
        linha_vel.addWidget(QLabel(tr("Velocidade mínima:")))
        linha_vel.addWidget(self.sp_min)
        linha_vel.addSpacing(12)
        linha_vel.addWidget(QLabel(tr("Máxima:")))
        linha_vel.addWidget(self.sp_max)
        linha_vel.addStretch()
        nota = QLabel(tr("A velocidade máxima vale para os downloads de vídeo e do Google Drive. A mínima não existe de verdade "
                         "nos downloads: se a conexão cair abaixo dela, o download de vídeo é reiniciado (não vale para o Drive)."))
        nota.setObjectName("rotulo")
        nota.setWordWrap(True)
        self._velocidade_padrao(self.ck_vel_padrao.isChecked())

        col = QVBoxLayout()
        col.setSpacing(8)
        col.addWidget(QLabel("<b>⚙ " + tr("Configurações") + "</b>"))
        col.addLayout(linha_fechar)
        col.addWidget(QLabel(tr("<b>Velocidade da internet</b>")))
        col.addWidget(self.ck_vel_padrao)
        col.addLayout(linha_vel)
        col.addWidget(nota)
        return col

    def _velocidade_padrao(self, padrao):
        self.sp_min.setEnabled(not padrao)
        self.sp_max.setEnabled(not padrao)

    # ------------------------------------------------------- atualizações
    def buscar_atualizacao(self):
        self.btn_atualizar.setEnabled(False)
        self.lb_atualizacao.setText(tr("Procurando…"))
        self._busca = BuscaVersao()
        self._busca.achou.connect(self._resultado)
        self._busca.falhou.connect(self._sem_resposta)
        self._busca.start()

    def _resultado(self, versao):
        self.btn_atualizar.setEnabled(True)
        if versao.mais_nova:
            self.lb_atualizacao.setText(tr("Versão {v} disponível!", v=versao.numero))
            JanelaAtualizacao(versao, self).exec()
        else:
            self.lb_atualizacao.setText(tr("Você já tem a versão mais nova ✓"))

    def _sem_resposta(self, _erro):
        self.btn_atualizar.setEnabled(True)
        self.lb_atualizacao.setText(tr("Não deu para verificar agora (sem internet?)"))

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
