"""Aba Baixar Vídeo: versão visual do Baixar_Video.bat, com fila de links."""

import os
import subprocess
from dataclasses import dataclass, field

from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton,
)

from ..core import ferramentas, tema
from ..core.config import config
from ..core.processo import Execucao
from ..core.ytdlp import (
    QUALIDADES, Pedido, corrigir_link, ler_linha, montar_comando, parece_link, tempo_valido,
)
from .base import AvisoFerramentas, Modulo, cartao, rotulo
from .fila import TabelaFila, abrir_pasta, mostrar_no_explorer
from ..core.idioma import tr

COL_VIDEO = 0


@dataclass
class ItemFila:
    pedido: Pedido
    estado: str = "aguardando"   # aguardando, rodando, ok, erro, parado
    titulo: str = ""
    arquivo: str = ""
    erros: list = field(default_factory=list)


class BaixarVideo(Modulo):
    NOME = tr("Baixar vídeo")
    ICONE = "baixar"
    DESCRICAO = (tr("Cole links do YouTube, Instagram, TikTok e outros. O vídeo vem em H.264/MP4, "
                 "pronto para o Premiere. Dá para baixar só um trecho."))

    def montar(self):
        self.execucao: Execucao | None = None
        self.atual: ItemFila | None = None
        self.pausado = False
        self.sucessos_no_lote = 0

        self.aviso = AvisoFerramentas(["yt-dlp", "ffmpeg"])
        self.aviso.mudou.connect(self._ferramentas_mudaram)
        self.layout_raiz.addWidget(self.aviso)

        # Entrada
        self.ed_link = QLineEdit()
        self.ed_link.setPlaceholderText(tr("Cole aqui o link do vídeo (pode colar vários de uma vez)"))
        self.ed_link.returnPressed.connect(self._adicionar)
        btn_colar = QPushButton(tr("Colar"))
        btn_colar.clicked.connect(self._colar)
        linha_link = QHBoxLayout()
        linha_link.addWidget(self.ed_link, 1)
        linha_link.addWidget(btn_colar)

        self.ed_ini = QLineEdit()
        self.ed_ini.setPlaceholderText(tr("início"))
        self.ed_fim = QLineEdit()
        self.ed_fim.setPlaceholderText(tr("fim"))
        for ed in (self.ed_ini, self.ed_fim):
            ed.setFixedWidth(110)
            ed.setToolTip(tr("Exemplos: 90 (segundos), 01:30 ou 01:15:00.\nDeixe vazio para baixar inteiro."))
            ed.textChanged.connect(self._validar_tempos)
            ed.returnPressed.connect(self._adicionar)
        self.cb_qualidade = QComboBox()
        for chave, nome in QUALIDADES.items():
            self.cb_qualidade.addItem(nome, chave)
        self.btn_add = QPushButton(tr("Adicionar e baixar"))
        self.btn_add.setObjectName("primario")
        self.btn_add.clicked.connect(self._adicionar)

        grade = QGridLayout()
        grade.setHorizontalSpacing(10)
        grade.addWidget(rotulo(tr("CORTE (OPCIONAL)")), 0, 0, 1, 2)
        grade.addWidget(rotulo(tr("FORMATO")), 0, 2)
        grade.addWidget(self.ed_ini, 1, 0)
        grade.addWidget(self.ed_fim, 1, 1)
        grade.addWidget(self.cb_qualidade, 1, 2)
        grade.setColumnStretch(3, 1)
        grade.addWidget(self.btn_add, 1, 4)
        self.layout_raiz.addWidget(cartao(linha_link, grade))

        # Fila
        self.tabela = TabelaFila([(tr("VÍDEO"), 0), (tr("TRECHO"), 130), (tr("FORMATO"), 110)])
        self.tabela.doubleClicked.connect(self._abrir_item)
        self.layout_raiz.addWidget(self.tabela, 1)
        QShortcut(QKeySequence.Delete, self.tabela, activated=self._remover)

        # Rodapé
        self.lb_pasta = QLabel()
        self.lb_pasta.setObjectName("rotulo")
        btn_pasta = QPushButton(tr("Alterar pasta"))
        btn_pasta.clicked.connect(self._escolher_pasta)
        btn_abrir = QPushButton(tr("Abrir pasta"))
        btn_abrir.clicked.connect(lambda: abrir_pasta(config.get("pasta_saida")))
        self.ck_abrir = QCheckBox(tr("Abrir pasta ao terminar"))
        self.ck_abrir.setChecked(bool(config.get("abrir_pasta_ao_terminar")))
        self.ck_abrir.toggled.connect(lambda v: config.set("abrir_pasta_ao_terminar", v))

        btn_atualizar = QPushButton(tr("Atualizar yt-dlp"))
        btn_atualizar.setToolTip(tr("O YouTube muda com frequência. Se os downloads começarem a falhar, atualize."))
        btn_atualizar.clicked.connect(self._atualizar_ytdlp)
        btn_limpar = QPushButton(tr("Limpar concluídos"))
        btn_limpar.clicked.connect(lambda: self.tabela.remover_onde(lambda i: i.estado == "ok"))
        self.btn_parar = QPushButton(tr("Parar"))
        self.btn_parar.clicked.connect(self._parar_ou_continuar)

        rod1 = QHBoxLayout()
        rod1.addWidget(rotulo(tr("SALVAR EM")))
        rod1.addWidget(self.lb_pasta, 1)
        rod1.addWidget(btn_pasta)
        rod1.addWidget(btn_abrir)
        rod2 = QHBoxLayout()
        rod2.addWidget(self.ck_abrir)
        rod2.addStretch()
        rod2.addWidget(btn_atualizar)
        rod2.addWidget(btn_limpar)
        rod2.addWidget(self.btn_parar)
        self.layout_raiz.addLayout(rod1)
        self.layout_raiz.addLayout(rod2)

        self.lb_pasta.setText(config.get("pasta_saida"))
        self._ferramentas_mudaram()
        self._atualizar_botoes()

    # ------------------------------------------------------------ ferramentas
    @property
    def ytdlp(self):
        return self.aviso.caminhos.get("yt-dlp")

    @property
    def ffmpeg(self):
        return self.aviso.caminhos.get("ffmpeg")

    def _ferramentas_mudaram(self):
        self.btn_add.setEnabled(self.ytdlp is not None)

    def _atualizar_ytdlp(self):
        if not self.ytdlp:
            return
        try:
            r = subprocess.run([str(self.ytdlp), "-U"], capture_output=True, text=True, timeout=180,
                               creationflags=ferramentas.sem_janela(), encoding="utf-8", errors="replace")
            saida = (r.stdout + r.stderr).strip().splitlines()
            QMessageBox.information(self, tr("Atualizar yt-dlp"), "\n".join(saida[-4:]) or tr("Pronto."))
        except Exception as e:
            QMessageBox.warning(self, tr("Atualizar yt-dlp"), tr("Não foi possível atualizar:\n{erro}", erro=e))

    # ------------------------------------------------------------------- fila
    def _colar(self):
        texto = QGuiApplication.clipboard().text().strip()
        if texto:
            self.ed_link.setText(texto.replace("\n", " "))
            self.ed_link.setFocus()

    def _validar_tempos(self):
        for ed in (self.ed_ini, self.ed_fim):
            ed.setStyleSheet("" if tempo_valido(ed.text()) else f"border-color: {tema.ERRO};")

    def _adicionar(self):
        if not self.ytdlp:
            return
        links = [corrigir_link(p) for p in self.ed_link.text().split()]
        links = [l for l in links if parece_link(l)]
        if not links:
            self.ed_link.setStyleSheet(f"border-color: {tema.ERRO};")
            self.ed_link.setFocus()
            return
        if not (tempo_valido(self.ed_ini.text()) and tempo_valido(self.ed_fim.text())):
            return
        self.ed_link.setStyleSheet("")
        q = self.cb_qualidade.currentData()
        fmt = "WAV" if q == "wav" else ("MP4" if q == "melhor" else f"MP4 {q}p")
        for link in links:
            item = ItemFila(Pedido(link, self.ed_ini.text(), self.ed_fim.text(), q))
            self.tabela.adicionar(item, [link, item.pedido.descricao_corte(), fmt])
        self.ed_link.clear()
        self.ed_ini.clear()
        self.ed_fim.clear()
        self.pausado = False
        self._proximo()

    def _proximo(self):
        if self.execucao or self.pausado:
            return
        pendente = next((i for i in self.tabela.itens if i.estado == "aguardando"), None)
        if not pendente:
            self._atualizar_botoes()
            if self.sucessos_no_lote and self.ck_abrir.isChecked():
                abrir_pasta(config.get("pasta_saida"))
            self.sucessos_no_lote = 0
            return
        self._iniciar(pendente)

    def _iniciar(self, item: ItemFila):
        pasta = config.get("pasta_saida")
        os.makedirs(pasta, exist_ok=True)
        cmd = montar_comando(item.pedido, str(self.ytdlp), pasta, str(self.ffmpeg) if self.ffmpeg else None)
        self.atual = item
        item.estado = "rodando"
        item.erros.clear()
        self.tabela.status(item, tr("Começando…"))
        self.tabela.progresso(item, None)
        self.execucao = Execucao(cmd, self)
        self.execucao.linha.connect(self._linha)
        self.execucao.terminou.connect(self._terminou)
        self.execucao.iniciar()
        self._atualizar_botoes()

    def _linha(self, linha):
        item = self.atual
        if not item:
            return
        ev = ler_linha(linha)
        if ev.tipo == "titulo":
            item.titulo = ev.valor
            self.tabela.texto(item, COL_VIDEO, ev.valor, dica=item.pedido.link)
        elif ev.tipo == "progresso":
            if ev.percentual is not None:
                self.tabela.progresso(item, ev.percentual)
                partes = [f"{ev.percentual:.0f}%"]
                if ev.velocidade:
                    partes.append(ev.velocidade)
                if ev.restante:
                    partes.append(tr("falta {tempo}", tempo=ev.restante))
                self.tabela.status(item, " · ".join(partes))
            else:
                self.tabela.status(item, tr("Baixando…"))
        elif ev.tipo == "fase":
            self.tabela.progresso(item, None)
            self.tabela.status(item, ev.valor)
        elif ev.tipo == "arquivo":
            item.arquivo = ev.valor
        elif ev.tipo == "erro":
            item.erros.append(ev.valor)

    def _terminou(self, codigo):
        item, self.atual = self.atual, None
        self.execucao = None
        if item is None or item not in self.tabela.itens:
            self._proximo()
            return
        if item.estado == "parado":
            self.tabela.progresso(item, 0)
            self.tabela.status(item, tr("Parado"), "parado")
        elif codigo == 0:
            item.estado = "ok"
            self.tabela.progresso(item, 100)
            self.tabela.status(item, tr("Pronto ✓"), "ok")
            self.sucessos_no_lote += 1
        else:
            item.estado = "erro"
            self.tabela.progresso(item, 0)
            self.tabela.status(item, tr("Erro: clique 2x"), "erro",
                               dica="\n".join(item.erros) or tr("O yt-dlp terminou com erro."))
        self._proximo()

    def _parar_ou_continuar(self):
        if self.execucao and self.atual:
            self.pausado = True
            self.atual.estado = "parado"
            self.execucao.parar()
        else:
            self.pausado = False
            for i in self.tabela.itens:
                if i.estado == "parado":
                    i.estado = "aguardando"
                    self.tabela.status(i, tr("Na fila"))
            self._proximo()
        self._atualizar_botoes()

    def _atualizar_botoes(self):
        if self.execucao:
            self.btn_parar.setText(tr("Parar"))
            self.btn_parar.setEnabled(True)
        else:
            self.btn_parar.setText(tr("Continuar"))
            self.btn_parar.setEnabled(any(i.estado == "parado" for i in self.tabela.itens))

    def _remover(self):
        self.tabela.remover_selecionados(lambda i: i is not self.atual)
        self._atualizar_botoes()

    def _abrir_item(self, indice):
        item = self.tabela.itens[indice.row()]
        if item.estado == "erro":
            QMessageBox.warning(self, tr("Erro no download"),
                                f"{item.pedido.link}\n\n" + ("\n".join(item.erros[-5:]) or tr("Erro desconhecido."))
                                + "\n\n" + tr("Dica: tente o botão “Atualizar yt-dlp”."))
        elif item.arquivo and os.path.exists(item.arquivo):
            mostrar_no_explorer(item.arquivo)

    def _escolher_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, tr("Onde salvar os vídeos?"), config.get("pasta_saida"))
        if pasta:
            config.set("pasta_saida", os.path.normpath(pasta))
            self.lb_pasta.setText(config.get("pasta_saida"))

    # ------------------------------------------------------------- ciclo vida
    def ocupado(self):
        return self.execucao is not None

    def ao_fechar(self):
        self.pausado = True
        if self.execucao:
            self.execucao.parar(esperar=True)
