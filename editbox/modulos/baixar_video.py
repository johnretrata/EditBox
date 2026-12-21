"""Aba Baixar Vídeo: versão visual do Baixar_Video.bat, com fila de links."""

import os
import subprocess
from dataclasses import dataclass, field

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton,
)

from ..core import ferramentas, tema
from ..core.config import config
from ..core.processo import Execucao
from ..core.ytdlp import (
    QUALIDADES, Pedido, corrigir_link, ler_linha, montar_comando, texto_tamanho, parece_link, tempo_valido,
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
    do_zero: bool = False        # "Reiniciar": ignora o que já tinha sido baixado
    reiniciar: bool = False      # reiniciar um item que está rodando: para e volta para a fila
    ultimo_pct: float = 0


# estados: aguardando, rodando, ok, erro, parado (cancelado) e pausado (guarda o que já baixou)
_ESTADOS_PARADOS = ("parado", "pausado")


class CampoLinks(QPlainTextEdit):
    """Caixa para colar um ou vários links (um por linha). Enter envia; Shift+Enter quebra a linha."""

    enviar = Signal()

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and not (ev.modifiers() & Qt.ShiftModifier):
            self.enviar.emit()
        else:
            super().keyPressEvent(ev)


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
        self.ed_link = CampoLinks()
        self.ed_link.setPlaceholderText(tr("Cole aqui o link do vídeo. Pode colar vários de uma vez, um por linha."))
        self.ed_link.setFixedHeight(64)
        self.ed_link.enviar.connect(self._adicionar)
        btn_colar = QPushButton(tr("Colar"))
        btn_colar.clicked.connect(self._colar)
        linha_link = QHBoxLayout()
        linha_link.addWidget(self.ed_link, 1)
        linha_link.addWidget(btn_colar, 0, Qt.AlignTop)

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
        self.tabela = TabelaFila([(tr("VÍDEO"), 0), (tr("TRECHO"), 130), (tr("FORMATO"), 110)], reordenavel=True, chave="baixar_video")
        self.tabela.setSelectionMode(TabelaFila.ExtendedSelection)
        self.tabela.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabela.customContextMenuRequested.connect(self._menu_item)
        self.tabela.reordenado.connect(self._salvar)
        self.tabela.setToolTip(tr("Arraste as linhas para mudar a ordem. Botão direito para mais opções."))
        self.tabela.doubleClicked.connect(self._abrir_item)
        self.layout_raiz.addWidget(self.tabela, 1)
        QShortcut(QKeySequence.Delete, self.tabela, activated=self._remover)
        self.tabela.ao_limpar = self._limpar_tudo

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
        btn_limpar.clicked.connect(self._limpar_concluidos)
        btn_limpar_tudo = QPushButton(tr("Limpar lista"))
        btn_limpar_tudo.clicked.connect(self._limpar_tudo)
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
        rod2.addWidget(btn_limpar_tudo)
        rod2.addWidget(self.btn_parar)
        self.layout_raiz.addLayout(rod1)
        self.layout_raiz.addLayout(rod2)

        self.lb_pasta.setText(config.get("pasta_saida"))
        self._ferramentas_mudaram()
        self._carregar()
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
            self.ed_link.setPlainText("\n".join(texto.split()))
            self.ed_link.setFocus()

    def _validar_tempos(self):
        for ed in (self.ed_ini, self.ed_fim):
            ed.setStyleSheet("" if tempo_valido(ed.text()) else f"border-color: {tema.ERRO};")

    @staticmethod
    def _formato(q):
        return "WAV" if q == "wav" else ("MP4" if q == "melhor" else f"MP4 {q}p")

    @staticmethod
    def _chave_link(link):
        return link.strip().rstrip("/").lower()

    def _adicionar(self):
        if not self.ytdlp:
            return
        links = []
        for p in self.ed_link.toPlainText().split():
            p = corrigir_link(p)
            if parece_link(p) and self._chave_link(p) not in {self._chave_link(l) for l in links}:
                links.append(p)
        if not links:
            self.ed_link.setStyleSheet(f"border-color: {tema.ERRO};")
            self.ed_link.setFocus()
            return
        if not (tempo_valido(self.ed_ini.text()) and tempo_valido(self.ed_fim.text())):
            return
        self.ed_link.setStyleSheet("")

        # Avisa quando o link já está na fila (ou já foi baixado) e pergunta o que fazer.
        existentes = {self._chave_link(i.pedido.link): i for i in self.tabela.itens}
        repetidos = [l for l in links if self._chave_link(l) in existentes]
        if repetidos:
            escolha = self._perguntar_repetidos(repetidos, existentes, novos=len(links) - len(repetidos))
            if escolha == "cancelar":
                return
            if escolha == "novos":
                links = [l for l in links if l not in repetidos]

        q = self.cb_qualidade.currentData()
        for link in links:
            item = ItemFila(Pedido(link, self.ed_ini.text(), self.ed_fim.text(), q))
            self.tabela.adicionar(item, [link, item.pedido.descricao_corte(), self._formato(q)])
        self.ed_link.clear()
        self.ed_ini.clear()
        self.ed_fim.clear()
        self.pausado = False
        self._salvar()
        self._proximo()

    def _perguntar_repetidos(self, repetidos, existentes, novos):
        nomes = {"aguardando": tr("na fila"), "rodando": tr("baixando agora"), "ok": tr("já baixado"),
                 "erro": tr("com erro"), "parado": tr("parado"), "pausado": tr("pausado")}
        if len(repetidos) == 1:
            estado = nomes.get(existentes[self._chave_link(repetidos[0])].estado, "")
            texto = tr("Este link já está na lista ({estado}):\n{link}\n\nQuer baixar de novo mesmo assim?",
                       estado=estado, link=repetidos[0])
        else:
            lista = "\n".join(repetidos[:5]) + ("\n…" if len(repetidos) > 5 else "")
            texto = tr("{n} links já estão na lista:\n{lista}\n\nQuer baixar de novo mesmo assim?",
                       n=len(repetidos), lista=lista)
        caixa = QMessageBox(QMessageBox.Question, tr("Link repetido"), texto, parent=self)
        b_sim = caixa.addButton(tr("Baixar mesmo assim"), QMessageBox.AcceptRole)
        b_novos = caixa.addButton(tr("Só os novos"), QMessageBox.ActionRole) if novos else None
        b_nao = caixa.addButton(tr("Não baixar"), QMessageBox.RejectRole)
        caixa.setDefaultButton(b_nao)
        caixa.setEscapeButton(b_nao)
        caixa.exec()
        clicado = caixa.clickedButton()
        if clicado is b_sim:
            return "todos"
        if b_novos is not None and clicado is b_novos:
            return "novos"
        return "cancelar"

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
        if item.do_zero:
            cmd.insert(1, "--no-continue")
            item.do_zero = False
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
                item.ultimo_pct = ev.percentual
                partes = [f"{ev.percentual:.0f}%"]
                if tam := texto_tamanho(ev.baixado, ev.total):
                    partes.append(tam)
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
        if item.reiniciar:
            item.reiniciar = False
            item.estado = "aguardando"
            item.do_zero = True
            self.tabela.progresso(item, 0)
            self.tabela.status(item, tr("Na fila"))
        elif item.estado in _ESTADOS_PARADOS:
            self.tabela.progresso(item, 0 if item.estado == "parado" else item.ultimo_pct)
            self.tabela.status(item, tr("Parado") if item.estado == "parado" else tr("Pausado"), "parado")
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
        self._salvar()
        self._proximo()

    def _parar_ou_continuar(self):
        if self.execucao and self.atual:
            self.pausado = True
            self.atual.estado = "parado"
            self.execucao.parar()
        else:
            self.pausado = False
            for i in self.tabela.itens:
                if i.estado in _ESTADOS_PARADOS:
                    self._por_na_fila(i)
            self._proximo()
        self._atualizar_botoes()

    def _atualizar_botoes(self):
        if self.execucao:
            self.btn_parar.setText(tr("Parar"))
            self.btn_parar.setEnabled(True)
        else:
            self.btn_parar.setText(tr("Continuar"))
            self.btn_parar.setEnabled(any(i.estado in _ESTADOS_PARADOS for i in self.tabela.itens))

    def _remover(self):
        self.tabela.remover_selecionados(lambda i: i is not self.atual)
        self._salvar()
        self._atualizar_botoes()

    def _limpar_tudo(self):
        self.tabela.limpar_confirmando(lambda i: i is not self.atual)
        self._salvar()
        self._atualizar_botoes()

    def _limpar_concluidos(self):
        self.tabela.remover_onde(lambda i: i.estado == "ok")
        self._salvar()

    def _abrir_item(self, indice):
        item = self.tabela.itens[indice.row()]
        if item.estado == "erro":
            QMessageBox.warning(self, tr("Erro no download"),
                                f"{item.pedido.link}\n\n" + ("\n".join(item.erros[-5:]) or tr("Erro desconhecido."))
                                + "\n\n" + tr("Dica: tente o botão “Atualizar yt-dlp”."))
        elif item.arquivo and os.path.exists(item.arquivo):
            mostrar_no_explorer(item.arquivo)

    # ------------------------------------------------- botão direito (por item)
    def _selecionados(self):
        linhas = sorted({i.row() for i in self.tabela.selectedIndexes()})
        return [self.tabela.itens[r] for r in linhas]

    def _por_na_fila(self, item, do_zero=False):
        item.estado = "aguardando"
        item.do_zero = do_zero
        self.tabela.progresso(item, 0)
        self.tabela.status(item, tr("Na fila"))

    def _menu_item(self, pos):
        r = self.tabela.rowAt(pos.y())
        if r < 0:   # área vazia: só "Selecionar tudo" e "Limpar lista"
            self.tabela.menu_contexto(pos, lambda itens: [])
            return
        if r not in {i.row() for i in self.tabela.selectedIndexes()}:
            self.tabela.selectRow(r)
        itens = self._selecionados()
        est = {i.estado for i in itens}
        menu = QMenu(self)
        a_pausar = menu.addAction(tr("Pausar"))
        a_pausar.setToolTip(tr("Guarda o que já baixou para continuar depois."))
        a_pausar.setEnabled(bool(est & {"rodando", "aguardando"}))
        a_parar = menu.addAction(tr("Parar"))
        a_parar.setEnabled(bool(est & {"rodando", "aguardando"}))
        a_cont = menu.addAction(tr("Continuar"))
        a_cont.setEnabled(bool(est & set(_ESTADOS_PARADOS)))
        a_reinic = menu.addAction(tr("Reiniciar do zero"))
        menu.addSeparator()
        a_seg = menu.addAction(tr("Baixar em seguida"))
        a_seg.setEnabled(bool(est - {"rodando", "ok"}))
        menu.addSeparator()
        a_pasta = menu.addAction(tr("Mostrar na pasta"))
        a_copiar = menu.addAction(tr("Copiar link"))
        a_remover = menu.addAction(tr("Remover da lista"))
        a_remover.setEnabled(any(i is not self.atual for i in itens))
        menu.addSeparator()
        a_todos = menu.addAction(tr("Selecionar tudo") + "\tCtrl+A")
        a_limpar = menu.addAction(tr("Limpar lista…"))
        menu.setToolTipsVisible(True)
        escolhida = menu.exec(self.tabela.viewport().mapToGlobal(pos))
        if escolhida is None:
            return
        if escolhida is a_pausar:
            self._parar_itens(itens, "pausado")
        elif escolhida is a_parar:
            self._parar_itens(itens, "parado")
        elif escolhida is a_cont:
            self._continuar_itens(itens)
        elif escolhida is a_reinic:
            self._reiniciar_itens(itens)
        elif escolhida is a_seg:
            self._baixar_em_seguida(itens)
        elif escolhida is a_pasta:
            existente = next((i.arquivo for i in itens if i.arquivo and os.path.exists(i.arquivo)), None)
            if existente:
                mostrar_no_explorer(existente)
            else:
                abrir_pasta(config.get("pasta_saida"))
        elif escolhida is a_copiar:
            QGuiApplication.clipboard().setText("\n".join(i.pedido.link for i in itens))
        elif escolhida is a_remover:
            self._remover()
        elif escolhida is a_todos:
            self.tabela.selectAll()
        elif escolhida is a_limpar:
            self._limpar_tudo()

    def _parar_itens(self, itens, estado):
        rotulo_estado = tr("Pausado") if estado == "pausado" else tr("Parado")
        for item in itens:
            if item is self.atual and self.execucao:
                item.estado = estado
                self.execucao.parar()      # _terminou() mostra o status e a fila segue para o próximo
            elif item.estado == "aguardando":
                item.estado = estado
                self.tabela.status(item, rotulo_estado, "parado")
        self._salvar()
        self._atualizar_botoes()

    def _continuar_itens(self, itens):
        for item in itens:
            if item.estado in _ESTADOS_PARADOS:
                self._por_na_fila(item)
        self.pausado = False
        self._salvar()
        self._proximo()
        self._atualizar_botoes()

    def _reiniciar_itens(self, itens):
        for item in itens:
            if item is self.atual and self.execucao:
                item.reiniciar = True
                item.estado = "parado"
                self.execucao.parar()
            elif item.estado != "rodando":
                self._por_na_fila(item, do_zero=True)
        self.pausado = False
        self._salvar()
        self._proximo()
        self._atualizar_botoes()

    def _baixar_em_seguida(self, itens):
        itens = [i for i in itens if i.estado not in ("rodando", "ok")]
        for item in itens:
            self._por_na_fila(item)
        resto = [i for i in self.tabela.itens if i not in itens]
        pos = next((n for n, i in enumerate(resto) if i.estado == "aguardando"), len(resto))
        self.tabela.mover_para(itens, pos)
        self.pausado = False
        self._salvar()
        self._proximo()
        self._atualizar_botoes()

    # --------------------------------------------- fila guardada entre aberturas
    def _salvar(self):
        lista = []
        for i in self.tabela.itens:
            estado = "pausado" if i.estado in ("rodando", "aguardando") else i.estado
            lista.append({"link": i.pedido.link, "inicio": i.pedido.inicio, "fim": i.pedido.fim,
                          "qualidade": i.pedido.qualidade, "estado": estado, "titulo": i.titulo,
                          "arquivo": i.arquivo, "erros": i.erros[-5:]})
        config.set("fila_baixar_video", lista)

    def _carregar(self):
        """Traz de volta a fila da última vez. Nada volta a baixar sozinho: o que estava na fila fica pausado."""
        for d in config.get("fila_baixar_video", []) or []:
            try:
                ped = Pedido(d["link"], d.get("inicio", ""), d.get("fim", ""), d.get("qualidade", "melhor"))
                estado = d.get("estado", "pausado")
                item = ItemFila(ped, estado=estado, titulo=d.get("titulo", ""), arquivo=d.get("arquivo", ""),
                                erros=list(d.get("erros", [])))
            except (KeyError, TypeError, AttributeError):
                continue
            self.tabela.adicionar(item, [item.titulo or ped.link, ped.descricao_corte(), self._formato(ped.qualidade)])
            if item.titulo:
                self.tabela.texto(item, COL_VIDEO, item.titulo, dica=ped.link)
            if estado == "ok":
                self.tabela.progresso(item, 100)
                self.tabela.status(item, tr("Pronto ✓"), "ok")
            elif estado == "erro":
                self.tabela.status(item, tr("Erro: clique 2x"), "erro",
                                   dica="\n".join(item.erros) or tr("O yt-dlp terminou com erro."))
            else:
                item.estado = "pausado" if estado != "parado" else "parado"
                self.tabela.status(item, tr("Parado") if estado == "parado" else tr("Pausado"), "parado")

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
        self._salvar()
        if self.execucao:
            self.execucao.parar(esperar=True)
