"""Tabela de fila usada pelas abas (download, conversão, extração): colunas de texto + progresso + status."""

import os
import subprocess
import sys

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QHBoxLayout, QHeaderView, QMenu, QMessageBox, QProgressBar, QTableWidget,
    QTableWidgetItem, QWidget,
)

from ..core import tema
from ..core.config import config
from ..core.idioma import tr

CORES = {"ok": tema.OK, "erro": tema.ERRO, "parado": tema.TEXTO_SUAVE}


class TabelaFila(QTableWidget):
    """colunas: lista de (TÍTULO, largura) — largura 0 estica. Progresso e Status são adicionadas no fim."""

    reordenado = Signal()   # o usuário arrastou linhas para outra posição (só com reordenavel=True)

    def __init__(self, colunas, parent=None, reordenavel=False, chave=None):
        super().__init__(0, len(colunas) + 2, parent)
        self.itens = []
        self.n = len(colunas)
        self._dados = {}   # id(item) -> o que a linha mostra (para remontar a tabela depois de arrastar)
        self.setHorizontalHeaderLabels([c for c, _ in colunas] + [tr("PROGRESSO"), tr("STATUS")])
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)   # Ctrl+A, Shift e Ctrl funcionam
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setWordWrap(False)
        self.verticalHeader().setDefaultSectionSize(40)
        if reordenavel:
            self.setDragEnabled(True)
            self.setAcceptDrops(True)
            self.viewport().setAcceptDrops(True)
            self.setDragDropMode(QAbstractItemView.InternalMove)
            self.setDragDropOverwriteMode(False)
            self.setDropIndicatorShown(True)
            self.setDefaultDropAction(Qt.MoveAction)
        cab = self.horizontalHeader()
        cab.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        cab.setMinimumSectionSize(50)
        # Todas as colunas se ajustam arrastando a divisória; só a última (Status) estica para sobrar espaço.
        cab.setSectionResizeMode(QHeaderView.Interactive)
        for i, (_, larg) in enumerate(colunas + [("", 140), ("", 210)]):
            self.setColumnWidth(i, larg or 360)
        cab.setStretchLastSection(True)
        self.ao_limpar = None   # a aba define: função chamada por "Limpar lista" no menu do botão direito
        self._chave_lista = None
        self._restaurando = False
        QShortcut(QKeySequence.SelectAll, self, activated=self.selectAll).setContext(Qt.WidgetShortcut)
        # Largura das colunas lembrada entre aberturas: config "colunas_<chave>" = lista de larguras.
        self._chave_larguras = f"colunas_{chave}" if chave else None
        if self._chave_larguras:
            self._restaurar_larguras()
            self._timer_larg = QTimer(self)
            self._timer_larg.setSingleShot(True)
            self._timer_larg.setInterval(400)
            self._timer_larg.timeout.connect(self._salvar_larguras)
            cab.sectionResized.connect(lambda *_: self._timer_larg.start())

    def _restaurar_larguras(self):
        salvo = config.get(self._chave_larguras)
        if not isinstance(salvo, list) or len(salvo) != self.columnCount():
            return   # config antigo (sem a chave) ou número de colunas mudou: mantém o padrão
        for i, larg in enumerate(salvo):
            if isinstance(larg, int) and 50 <= larg <= 3000:
                self.setColumnWidth(i, larg)

    def _salvar_larguras(self):
        larguras = [self.columnWidth(i) for i in range(self.columnCount())]
        if larguras != config.get(self._chave_larguras):
            config.set(self._chave_larguras, larguras)

    def selecionados(self):
        return [self.itens[r] for r in sorted({i.row() for i in self.selectedIndexes()})]

    def menu_contexto(self, pos, montar):
        """Menu do botão direito. `montar(itens)` devolve a lista de (texto, função, habilitado); None = separador.

        No fim vêm sempre "Selecionar tudo" e (se a aba definiu ao_limpar) "Limpar lista…".
        Clicar numa área vazia mostra só esses dois."""
        r = self.rowAt(pos.y())
        menu = QMenu(self)
        funcoes = {}
        if r >= 0:
            if r not in {i.row() for i in self.selectedIndexes()}:
                self.selectRow(r)
            for entrada in montar(self.selecionados()):
                if entrada is None:
                    menu.addSeparator()
                    continue
                texto, funcao, habilitado = entrada
                acao = menu.addAction(texto)
                acao.setEnabled(bool(habilitado))
                funcoes[acao] = funcao
            menu.addSeparator()
        acao = menu.addAction(tr("Selecionar tudo") + "\tCtrl+A")
        acao.setEnabled(bool(self.itens))
        funcoes[acao] = self.selectAll
        if self.ao_limpar:
            acao = menu.addAction(tr("Limpar lista…"))
            acao.setEnabled(bool(self.itens))
            funcoes[acao] = self.ao_limpar
        escolhida = menu.exec(self.viewport().mapToGlobal(pos))
        if escolhida in funcoes:
            funcoes[escolhida]()

    def limpar_confirmando(self, pode=lambda item: True):
        """Pergunta e esvazia a lista (menos o que `pode` recusa, ex.: o item rodando). Não apaga arquivos do disco."""
        if not self.itens:
            return
        if QMessageBox.question(
                self, tr("Limpar lista"),
                tr("Tirar todos os {n} itens desta lista? Os arquivos no computador não são apagados.", n=len(self.itens)),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.remover_onde(pode)

    # --- lista guardada entre aberturas (config.json, chave "lista_<aba>")
    def persistir(self, chave, para_dict, de_dict):
        """Liga o salvamento automático. `para_dict(item)` e `de_dict(dict)` convertem o item da aba."""
        self._chave_lista = f"lista_{chave}"
        self._para, self._de = para_dict, de_dict
        self._timer_lista = QTimer(self)
        self._timer_lista.setSingleShot(True)
        self._timer_lista.setInterval(1000)
        self._timer_lista.timeout.connect(self.salvar_agora)
        QApplication.instance().aboutToQuit.connect(self.salvar_agora)

    def agendar_salvar(self):
        if self._chave_lista and not self._restaurando and not self._timer_lista.isActive():
            self._timer_lista.start()

    def salvar_agora(self):
        if not self._chave_lista or self._restaurando:
            return
        lista = []
        for it in self.itens:
            d = self._dados[id(it)]
            try:
                lista.append({"d": self._para(it), "textos": d["textos"], "dicas": {str(k): v for k, v in d["dicas"].items()},
                              "status": list(d["status"]), "prog": d["prog"] or 0})
            except Exception:
                continue
        if lista != config.get(self._chave_lista, []):
            config.set(self._chave_lista, lista)

    def restaurar(self):
        """Traz de volta a lista da última vez; devolve os itens. A aba deve ajustar os que estavam em andamento."""
        itens = []
        self._restaurando = True
        try:
            for e in config.get(self._chave_lista, []) or []:
                try:
                    item = self._de(e["d"])
                    self.adicionar(item, e["textos"])
                    d = self._dados[id(item)]
                    for k, v in e.get("dicas", {}).items():
                        d["dicas"][int(k)] = v
                        self.item(self.linha(item), int(k)).setToolTip(v)
                    self.progresso(item, e.get("prog", 0))
                    st = e.get("status") or d["status"]
                    d["status"] = (st[0], st[1], st[2])
                    self._pintar_status(self.linha(item), d["status"])
                    itens.append(item)
                except Exception:
                    continue
        finally:
            self._restaurando = False
        return itens

    # --- linhas
    def adicionar(self, item, textos):
        self.itens.append(item)
        self._dados[id(item)] = {"textos": list(textos), "dicas": {}, "status": (tr("Na fila"), None, None),
                                 "prog": 0}
        self._montar_linha(self.rowCount(), item)
        self.agendar_salvar()

    def _montar_linha(self, r, item):
        d = self._dados[id(item)]
        self.insertRow(r)
        for i, t in enumerate(d["textos"]):
            cel = QTableWidgetItem(t)
            if i in d["dicas"]:
                cel.setToolTip(d["dicas"][i])
            self.setItem(r, i, cel)
        barra = QProgressBar()
        barra.setTextVisible(False)
        barra.setFixedHeight(8)
        caixa = QWidget()
        lc = QHBoxLayout(caixa)
        lc.setContentsMargins(8, 0, 8, 0)
        lc.addWidget(barra)
        self.setCellWidget(r, self.n, caixa)
        self._pintar_progresso(barra, d["prog"])
        self.setItem(r, self.n + 1, QTableWidgetItem())
        self._pintar_status(r, d["status"])

    def linha(self, item) -> int:
        return self.itens.index(item)

    def texto(self, item, coluna, texto, dica=None):
        d = self._dados[id(item)]
        d["textos"][coluna] = texto
        cel = self.item(self.linha(item), coluna)
        cel.setText(texto)
        if dica is not None:
            d["dicas"][coluna] = dica
            cel.setToolTip(dica)
        self.agendar_salvar()

    def _pintar_status(self, r, st):
        texto, estado, dica = st
        cel = self.item(r, self.n + 1)
        cel.setText(texto)
        cel.setForeground(QColor(CORES.get(estado, tema.TEXTO)))
        if dica is not None:
            cel.setToolTip(dica)

    def status(self, item, texto, estado=None, dica=None):
        d = self._dados[id(item)]
        if dica is None and d["status"][2] is not None and estado == d["status"][1]:
            dica = d["status"][2]
        d["status"] = (texto, estado, dica)
        self._pintar_status(self.linha(item), d["status"])
        self.agendar_salvar()

    @staticmethod
    def _pintar_progresso(barra, valor):
        if valor is None:
            barra.setRange(0, 0)
        else:
            barra.setRange(0, 100)
            barra.setValue(int(valor))

    def progresso(self, item, valor):
        """valor 0–100, ou None para a animação de 'trabalhando'."""
        self._dados[id(item)]["prog"] = valor
        barra = self.cellWidget(self.linha(item), self.n).findChild(QProgressBar)
        self._pintar_progresso(barra, valor)

    # --- arrastar para reordenar
    def dropEvent(self, ev):
        if self.dragDropMode() != QAbstractItemView.InternalMove or ev.source() is not self:
            return super().dropEvent(ev)
        ev.setDropAction(Qt.IgnoreAction)   # nós mesmos remontamos as linhas (o Qt perde as barras de progresso)
        ev.accept()
        mover = sorted({i.row() for i in self.selectedIndexes()})
        if not mover:
            return
        alvo = self.indexAt(ev.position().toPoint()).row()
        if alvo < 0:
            alvo = self.rowCount()
        elif self.dropIndicatorPosition() == QAbstractItemView.BelowItem:
            alvo += 1
        movidos = [self.itens[r] for r in mover]
        antes = sum(1 for r in mover if r < alvo)
        resto = [it for r, it in enumerate(self.itens) if r not in mover]
        pos = alvo - antes
        self.itens[:] = resto[:pos] + movidos + resto[pos:]
        self._remontar()
        self.clearSelection()
        for it in movidos:
            self.selectRow(self.linha(it))
        self.reordenado.emit()

    def _remontar(self):
        self.setRowCount(0)
        for r, it in enumerate(self.itens):
            self._montar_linha(r, it)
        self.agendar_salvar()

    def mover_para(self, itens, posicao):
        """Põe os itens (na ordem dada) a partir da posição `posicao` da lista (contada sem eles)."""
        resto = [i for i in self.itens if i not in itens]
        self.itens[:] = resto[:posicao] + list(itens) + resto[posicao:]
        self._remontar()
        self.reordenado.emit()

    def remover_selecionados(self, pode=lambda item: True):
        for r in sorted({i.row() for i in self.selectedIndexes()}, reverse=True):
            if pode(self.itens[r]):
                self.removeRow(r)
                self._dados.pop(id(self.itens[r]), None)
                del self.itens[r]
        self.agendar_salvar()

    def remover_onde(self, condicao):
        for r in range(len(self.itens) - 1, -1, -1):
            if condicao(self.itens[r]):
                self.removeRow(r)
                self._dados.pop(id(self.itens[r]), None)
                del self.itens[r]
        self.agendar_salvar()


def mostrar_no_explorer(arquivo):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(arquivo)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(arquivo)))


def abrir_pasta(pasta):
    os.makedirs(pasta, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))
