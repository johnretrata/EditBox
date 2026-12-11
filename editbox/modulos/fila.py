"""Tabela de fila usada pelas abas (download, conversão, extração): colunas de texto + progresso + status."""

import os
import subprocess
import sys

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QProgressBar, QTableWidget, QTableWidgetItem, QWidget,
)

from ..core import tema
from ..core.idioma import tr

CORES = {"ok": tema.OK, "erro": tema.ERRO, "parado": tema.TEXTO_SUAVE}


class TabelaFila(QTableWidget):
    """colunas: lista de (TÍTULO, largura) — largura 0 estica. Progresso e Status são adicionadas no fim."""

    def __init__(self, colunas, parent=None):
        super().__init__(0, len(colunas) + 2, parent)
        self.itens = []
        self.n = len(colunas)
        self.setHorizontalHeaderLabels([c for c, _ in colunas] + [tr("PROGRESSO"), tr("STATUS")])
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setWordWrap(False)
        self.verticalHeader().setDefaultSectionSize(40)
        cab = self.horizontalHeader()
        cab.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for i, (_, larg) in enumerate(colunas + [("", 140), ("", 210)]):
            if larg:
                cab.setSectionResizeMode(i, QHeaderView.Fixed)
                self.setColumnWidth(i, larg)
            else:
                cab.setSectionResizeMode(i, QHeaderView.Stretch)

    # --- linhas
    def adicionar(self, item, textos):
        r = self.rowCount()
        self.insertRow(r)
        self.itens.append(item)
        for i, t in enumerate(textos):
            self.setItem(r, i, QTableWidgetItem(t))
        barra = QProgressBar()
        barra.setRange(0, 100)
        barra.setTextVisible(False)
        barra.setFixedHeight(8)
        caixa = QWidget()
        lc = QHBoxLayout(caixa)
        lc.setContentsMargins(8, 0, 8, 0)
        lc.addWidget(barra)
        self.setCellWidget(r, self.n, caixa)
        self.setItem(r, self.n + 1, QTableWidgetItem(tr("Na fila")))

    def linha(self, item) -> int:
        return self.itens.index(item)

    def texto(self, item, coluna, texto, dica=None):
        cel = self.item(self.linha(item), coluna)
        cel.setText(texto)
        if dica is not None:
            cel.setToolTip(dica)

    def status(self, item, texto, estado=None, dica=None):
        cel = self.item(self.linha(item), self.n + 1)
        cel.setText(texto)
        cel.setForeground(QColor(CORES.get(estado, tema.TEXTO)))
        if dica is not None:
            cel.setToolTip(dica)

    def progresso(self, item, valor):
        """valor 0–100, ou None para a animação de 'trabalhando'."""
        barra = self.cellWidget(self.linha(item), self.n).findChild(QProgressBar)
        if valor is None:
            barra.setRange(0, 0)
        else:
            barra.setRange(0, 100)
            barra.setValue(int(valor))

    def remover_selecionados(self, pode=lambda item: True):
        for r in sorted({i.row() for i in self.selectedIndexes()}, reverse=True):
            if pode(self.itens[r]):
                self.removeRow(r)
                del self.itens[r]

    def remover_onde(self, condicao):
        for r in range(len(self.itens) - 1, -1, -1):
            if condicao(self.itens[r]):
                self.removeRow(r)
                del self.itens[r]


def mostrar_no_explorer(arquivo):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(arquivo)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(arquivo)))


def abrir_pasta(pasta):
    os.makedirs(pasta, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))
