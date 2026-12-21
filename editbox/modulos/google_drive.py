"""Aba Google Drive: versão visual do Baixar_GDrive.bat (rclone, sem winget, acesso só de leitura)."""

import os
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
)

from ..core import tema
from ..core.config import config
from ..core.processo import Execucao
from ..core.rclone import (
    REMOTE, cmd_baixar_arquivo, cmd_baixar_item, cmd_conectar, cmd_desconectar, cmd_listar, cmd_remotes,
    ler_link, ler_listagem, ler_stats, tamanho_legivel,
)
from .base import AvisoFerramentas, Modulo, cartao, rotulo
from .fila import TabelaFila, abrir_pasta, mostrar_no_explorer
from ..core.idioma import tr

PADRAO_PASTA = config.get("pasta_saida")


class ItemDrive:
    def __init__(self, nome, tamanho, pasta_id=None, arquivo_id=None):
        self.nome, self.tamanho = nome, tamanho
        self.pasta_id, self.arquivo_id = pasta_id, arquivo_id
        self.estado = "listado"   # listado, aguardando, rodando, ok, erro, parado
        self.erros = []


class GoogleDrive(Modulo):
    NOME = tr("Google Drive")
    ICONE = "drive"
    DESCRICAO = (tr("Cole o link de um arquivo ou de uma pasta do Drive. Numa pasta, escolha o que baixar. "
                 "O app só pede permissão de leitura na sua conta."))

    def montar(self):
        self.execucao = None
        self.atual = None
        self.conectado = False
        self.pausado = True
        self.baixou_algo = False

        self.aviso = AvisoFerramentas(["rclone"])
        self.aviso.mudou.connect(self._checar_conta)
        self.layout_raiz.addWidget(self.aviso)

        # Conta
        self.lb_conta = QLabel()
        self.btn_conta = QPushButton()
        self.btn_conta.clicked.connect(self._conectar_ou_desconectar)
        linha_conta = QHBoxLayout()
        linha_conta.addWidget(rotulo(tr("CONTA GOOGLE")))
        linha_conta.addWidget(self.lb_conta, 1)
        linha_conta.addWidget(self.btn_conta)

        # Link
        self.ed_link = QLineEdit()
        self.ed_link.setPlaceholderText(tr("Cole o link do Drive (arquivo ou pasta)"))
        self.ed_link.returnPressed.connect(self._abrir_link)
        btn_colar = QPushButton(tr("Colar"))
        btn_colar.clicked.connect(self._colar)
        self.btn_abrir = QPushButton(tr("Abrir link"))
        self.btn_abrir.setObjectName("primario")
        self.btn_abrir.clicked.connect(self._abrir_link)
        linha_link = QHBoxLayout()
        linha_link.addWidget(self.ed_link, 1)
        linha_link.addWidget(btn_colar)
        linha_link.addWidget(self.btn_abrir)
        self.layout_raiz.addWidget(cartao(linha_conta, linha_link))

        # Filtro + lista
        self.ed_filtro = QLineEdit()
        self.ed_filtro.setPlaceholderText(tr("Filtrar por nome…"))
        self.ed_filtro.textChanged.connect(self._filtrar)
        self.ck_todos = QCheckBox(tr("Marcar todos"))
        self.ck_todos.toggled.connect(self._marcar_todos)
        linha_filtro = QHBoxLayout()
        linha_filtro.addWidget(self.ed_filtro, 1)
        linha_filtro.addWidget(self.ck_todos)
        self.layout_raiz.addLayout(linha_filtro)

        self.tabela = TabelaFila([(tr("NOME"), 0), (tr("TAMANHO"), 110)], chave="google_drive")
        self.tabela.itemChanged.connect(lambda *_: self._atualizar_botoes())
        self.tabela.doubleClicked.connect(self._abrir_item)
        self.tabela.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabela.customContextMenuRequested.connect(
            lambda pos: self.tabela.menu_contexto(pos, self._itens_menu))
        self.layout_raiz.addWidget(self.tabela, 1)
        self.tabela.ao_limpar = self._limpar
        self.tabela.persistir("google_drive", self._item_para_dict, self._item_de_dict)

        # Rodapé
        self.lb_pasta = QLabel(config.get("drive_pasta", PADRAO_PASTA))
        self.lb_pasta.setObjectName("rotulo")
        btn_pasta = QPushButton(tr("Alterar pasta"))
        btn_pasta.clicked.connect(self._escolher_pasta)
        btn_abrir_pasta = QPushButton(tr("Abrir pasta"))
        btn_abrir_pasta.clicked.connect(lambda: abrir_pasta(self._destino()))
        # Chave própria: a aba Baixar vídeo tem a dela e uma não muda a outra sem a gente ver.
        self.ck_abrir = QCheckBox(tr("Abrir pasta ao terminar"))
        self.ck_abrir.setChecked(bool(config.get("drive_abrir_pasta_ao_terminar",
                                                 config.get("abrir_pasta_ao_terminar"))))
        self.ck_abrir.toggled.connect(lambda v: config.set("drive_abrir_pasta_ao_terminar", v))
        self.btn_baixar = QPushButton(tr("Baixar marcados"))
        self.btn_baixar.setObjectName("primario")
        self.btn_baixar.clicked.connect(self._baixar_ou_parar)
        rod1 = QHBoxLayout()
        rod1.addWidget(rotulo(tr("SALVAR EM")))
        rod1.addWidget(self.lb_pasta, 1)
        rod1.addWidget(btn_pasta)
        rod1.addWidget(btn_abrir_pasta)
        rod2 = QHBoxLayout()
        rod2.addWidget(self.ck_abrir)
        rod2.addStretch()
        btn_limpar = QPushButton(tr("Limpar lista"))
        btn_limpar.clicked.connect(self._limpar)
        rod2.addWidget(btn_limpar)
        rod2.addWidget(self.btn_baixar)
        self.layout_raiz.addLayout(rod1)
        self.layout_raiz.addLayout(rod2)

        self._restaurar_lista()
        self._checar_conta()

    @property
    def rclone(self):
        r = self.aviso.caminhos.get("rclone")
        return str(r) if r else None

    def _destino(self):
        return config.get("drive_pasta", PADRAO_PASTA)

    # ------------------------------------------------------------------ conta
    def _checar_conta(self):
        if not self.rclone:
            self.conectado = False
            self._mostrar_conta()
            return
        ex = Execucao(cmd_remotes(self.rclone), self)
        saida = []
        ex.linha.connect(saida.append)
        ex.terminou.connect(lambda _c: self._conta_lida(saida))
        ex.iniciar()

    def _conta_lida(self, linhas):
        self.conectado = any(l.strip() == f"{REMOTE}:" for l in linhas)
        self._mostrar_conta()

    def _mostrar_conta(self, texto=None):
        if texto:
            self.lb_conta.setText(texto)
        elif self.conectado:
            self.lb_conta.setText(f"<span style='color:{tema.OK}'>● {tr('Conectada')}</span>")
        else:
            self.lb_conta.setText(f"<span style='color:{tema.TEXTO_SUAVE}'>○ {tr('Não conectada')}</span>")
        self.btn_conta.setText(tr("Desconectar") if self.conectado else tr("Conectar conta Google"))
        self.btn_conta.setEnabled(bool(self.rclone) and not self.execucao)
        self._atualizar_botoes()

    def _conectar_ou_desconectar(self):
        if self.conectado:
            r = QMessageBox.question(self, tr("Desconectar"), tr("Desconectar a conta Google deste PC?\n"
                                     "(Os scripts .bat antigos também usam esta conexão.)"))
            if r == QMessageBox.Yes:
                self._rodar_simples(cmd_desconectar(self.rclone), self._checar_conta)
            return
        self._mostrar_conta(tr("O navegador vai abrir: entre na sua conta Google e clique em Permitir…"))
        self.btn_conta.setEnabled(False)
        self._rodar_simples(cmd_conectar(self.rclone), self._checar_conta)

    def _rodar_simples(self, cmd, depois):
        ex = Execucao(cmd, self)
        ex.terminou.connect(lambda _c: depois())
        ex.iniciar()

    # ------------------------------------------------------------------- link
    def _colar(self):
        self.ed_link.setText(QGuiApplication.clipboard().text().strip())
        self._abrir_link()

    def _abrir_link(self):
        if not (self.rclone and self.conectado) or self.execucao:
            return
        link = ler_link(self.ed_link.text())
        if not link:
            self.ed_link.setStyleSheet(f"border-color: {tema.ERRO};")
            return
        self.ed_link.setStyleSheet("")
        self.tabela.remover_onde(lambda i: i.estado != "rodando")
        if link.tipo == "arquivo":
            item = ItemDrive(tr("Arquivo do link ({id}…)", id=link.id[:10]), 0, arquivo_id=link.id)
            self._adicionar_linha(item, marcado=True)
            self.pausado = False
            self._enfileirar_marcados()
            return
        self.btn_abrir.setEnabled(False)
        self._mostrar_conta(tr("Carregando a lista da pasta…"))
        saida, ex = [], Execucao(cmd_listar(self.rclone, link.id), self)
        ex.linha.connect(saida.append)
        ex.terminou.connect(lambda c: self._listado(c, saida, link.id))
        ex.iniciar()

    def _listado(self, codigo, linhas, pasta_id):
        self.btn_abrir.setEnabled(True)
        self._mostrar_conta()
        itens = ler_listagem("\n".join(linhas))
        if codigo != 0 or not itens:
            erro = next((l for l in reversed(linhas) if "ERROR" in l or "error" in l), "")
            QMessageBox.warning(self, "Google Drive", tr("Nenhum arquivo encontrado, ou sem acesso a esta pasta.\n\n"
                                "Confira se o link está compartilhado com a sua conta.") + (f"\n\n{erro[-300:]}" if erro else ""))
            return
        for nome, tam in sorted(itens, key=lambda x: (x[1] >= 0, x[0].lower())):
            self._adicionar_linha(ItemDrive(nome, tam, pasta_id=pasta_id), marcado=False)
        self.ck_todos.setChecked(False)
        self._atualizar_botoes()

    def _adicionar_linha(self, item, marcado):
        nome = ("📁  " if item.nome.endswith("/") else "") + item.nome.rstrip("/")
        self.tabela.blockSignals(True)
        self.tabela.adicionar(item, [nome, tamanho_legivel(item.tamanho) if item.tamanho else ""])
        cel = self.tabela.item(self.tabela.linha(item), 0)
        cel.setFlags(cel.flags() | Qt.ItemIsUserCheckable)
        cel.setCheckState(Qt.Checked if marcado else Qt.Unchecked)
        self.tabela.status(item, "")
        self.tabela.blockSignals(False)

    # --- lista guardada entre aberturas (nada baixa sozinho)
    def _item_para_dict(self, item):
        return {"nome": item.nome, "tamanho": item.tamanho, "pasta_id": item.pasta_id, "arquivo_id": item.arquivo_id,
                "estado": item.estado, "erros": item.erros[-5:], "marcado": self._marcado(item)}

    @staticmethod
    def _item_de_dict(d):
        item = ItemDrive(d["nome"], d.get("tamanho", 0), d.get("pasta_id"), d.get("arquivo_id"))
        item.estado = d.get("estado", "listado")
        item.erros = list(d.get("erros", []))
        item.marcado_salvo = bool(d.get("marcado"))
        return item

    def _restaurar_lista(self):
        self.tabela.blockSignals(True)
        for item in self.tabela.restaurar():
            cel = self.tabela.item(self.tabela.linha(item), 0)
            cel.setFlags(cel.flags() | Qt.ItemIsUserCheckable)
            cel.setCheckState(Qt.Checked if item.marcado_salvo else Qt.Unchecked)
            if item.estado in ("aguardando", "rodando"):
                item.estado = "parado"
                self.tabela.progresso(item, 0)
                self.tabela.status(item, tr("Parado"), "parado")
        self.tabela.blockSignals(False)
        self._atualizar_botoes()

    def _limpar(self):
        self.tabela.limpar_confirmando(lambda i: i is not self.atual)
        self._atualizar_botoes()

    def _marcado(self, item):
        return self.tabela.item(self.tabela.linha(item), 0).checkState() == Qt.Checked

    def _filtrar(self, texto):
        busca = texto.lower()
        for r, item in enumerate(self.tabela.itens):
            self.tabela.setRowHidden(r, bool(busca) and busca not in item.nome.lower())

    def _marcar_todos(self, sim):
        self.tabela.blockSignals(True)
        for r in range(self.tabela.rowCount()):
            if not self.tabela.isRowHidden(r):
                self.tabela.item(r, 0).setCheckState(Qt.Checked if sim else Qt.Unchecked)
        self.tabela.blockSignals(False)
        self._atualizar_botoes()

    # --------------------------------------------------------------- download
    def _baixar_ou_parar(self):
        if self.execucao and self.atual:
            self.pausado = True
            self.atual.estado = "parado"
            self.execucao.parar()
            return
        self.pausado = False
        self._enfileirar_marcados()

    def _enfileirar_marcados(self):
        for item in self.tabela.itens:
            if self._marcado(item) and item.estado in ("listado", "parado", "erro"):
                item.estado = "aguardando"
                self.tabela.status(item, tr("Na fila"))
        self._proximo()

    def _proximo(self):
        if self.execucao or self.pausado:
            return
        item = next((i for i in self.tabela.itens if i.estado == "aguardando"), None)
        if not item:
            self.pausado = True
            self._atualizar_botoes()
            if self.baixou_algo and self.ck_abrir.isChecked():
                abrir_pasta(self._destino())
            self.baixou_algo = False
            return
        destino = self._destino()
        os.makedirs(destino, exist_ok=True)
        if item.arquivo_id:
            cmd = cmd_baixar_arquivo(self.rclone, item.arquivo_id, destino)
        else:
            cmd = cmd_baixar_item(self.rclone, item.pasta_id, item.nome, destino)
        self.atual = item
        item.estado = "rodando"
        item.erros = []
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
        if st := ler_stats(linha):
            pct, vel, eta, tam = st
            if pct is not None:
                self.tabela.progresso(item, pct)
                partes = [f"{pct}%"] + ([tam] if tam else []) + ([vel] if vel else []) + ([tr("falta {tempo}", tempo=eta)] if eta else [])
                self.tabela.status(item, " · ".join(partes))
        elif "ERROR" in linha or "Failed" in linha:
            item.erros.append(re.sub(r"^\S+ \S+ ", "", linha)[-300:])

    def _terminou(self, codigo):
        item, self.atual, self.execucao = self.atual, None, None
        if item is not None and item in self.tabela.itens:
            if item.estado == "parado":
                self.tabela.progresso(item, 0)
                self.tabela.status(item, tr("Parado"), "parado")
            elif codigo == 0 and not item.erros:
                item.estado = "ok"
                self.tabela.progresso(item, 100)
                self.tabela.status(item, tr("Pronto ✓"), "ok")
                self.baixou_algo = True
            else:
                item.estado = "erro"
                self.tabela.progresso(item, 0)
                # O .bat dizia "concluído com sucesso" mesmo quando o rclone falhava.
                self.tabela.status(item, tr("Erro (passe o mouse)"), "erro",
                                   dica="\n".join(item.erros[-4:]) or tr("O rclone terminou com erro."))
        self._proximo()

    def _atualizar_botoes(self):
        self.tabela.agendar_salvar()   # também guarda as caixas marcadas
        self.tabela.agendar_salvar()   # também guarda as caixas marcadas
        if self.execucao and self.atual:
            self.btn_baixar.setText(tr("Parar"))
            self.btn_baixar.setEnabled(True)
        else:
            self.btn_baixar.setText(tr("Baixar marcados"))
            self.btn_baixar.setEnabled(any(self._marcado(i) and i.estado != "ok" for i in self.tabela.itens))
        pronto = bool(self.rclone and self.conectado)
        self.btn_abrir.setEnabled(pronto)
        self.ed_link.setEnabled(pronto)

    def _itens_menu(self, itens):
        return [
            (tr("Marcar"), lambda: self._marcar_itens(itens, True), True),
            (tr("Desmarcar"), lambda: self._marcar_itens(itens, False), True),
            None,
            (tr("Mostrar na pasta"), lambda: self._mostrar(itens), any(i.estado == "ok" for i in itens)),
            (tr("Copiar nome"), lambda: QGuiApplication.clipboard().setText(
                "\n".join(i.nome.rstrip("/") for i in itens)), True),
            (tr("Remover da lista"), self._remover_itens, any(i is not self.atual for i in itens)),
        ]

    def _marcar_itens(self, itens, sim):
        self.tabela.blockSignals(True)
        for i in itens:
            self.tabela.item(self.tabela.linha(i), 0).setCheckState(Qt.Checked if sim else Qt.Unchecked)
        self.tabela.blockSignals(False)
        self._atualizar_botoes()

    def _mostrar(self, itens):
        item = next((i for i in itens if i.estado == "ok"), None)
        caminho = os.path.join(self._destino(), item.nome.rstrip("/")) if item and not item.arquivo_id else ""
        if caminho and os.path.exists(caminho):
            mostrar_no_explorer(caminho)
        else:
            abrir_pasta(self._destino())

    def _remover_itens(self):
        self.tabela.remover_selecionados(lambda i: i is not self.atual)
        self._atualizar_botoes()

    def _abrir_item(self, indice):
        """Duplo clique: item pronto aparece selecionado no Explorer; com erro, mostra o motivo."""
        item = self.tabela.itens[indice.row()]
        if item.estado == "erro":
            QMessageBox.warning(self, "Google Drive",
                                "\n".join(item.erros[-5:]) or tr("O rclone terminou com erro."))
        elif item.estado == "ok":
            caminho = os.path.join(self._destino(), item.nome.rstrip("/")) if not item.arquivo_id else ""
            if caminho and os.path.exists(caminho):
                mostrar_no_explorer(caminho)
            else:
                abrir_pasta(self._destino())

    def _escolher_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, tr("Onde salvar?"), self._destino())
        if pasta:
            config.set("drive_pasta", os.path.normpath(pasta))
            self.lb_pasta.setText(config.get("drive_pasta"))

    def ocupado(self):
        return self.atual is not None

    def ao_fechar(self):
        self.pausado = True
        if self.execucao:
            self.execucao.parar(esperar=True)
