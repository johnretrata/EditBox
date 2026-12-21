"""Base das abas que processam arquivos do computador com o ffmpeg (Converter, Extrair WAV).

A aba filha só diz: quais opções mostrar, qual pasta de saída usar e quais comandos rodar.
Arrastar arquivos, fila, progresso, parar/continuar e "tentar de novo com a CPU" ficam aqui.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
)

from ..core.config import config
from ..core.ffmpeg import LeitorProgresso, eh_video, nome_livre, videos_da_pasta
from ..core.processo import Execucao
from .base import AvisoFerramentas, Modulo, cartao
from .fila import TabelaFila, abrir_pasta, mostrar_no_explorer
from ..core.idioma import tr


@dataclass
class Trabalho:
    entrada: Path
    estado: str = "aguardando"   # aguardando, rodando, ok, erro, parado
    saida: Path | None = None
    erro: str = ""
    tentativas: list = field(default_factory=list)


class ZonaSoltar(QLabel):
    def __init__(self, texto):
        super().__init__(texto)
        self.setObjectName("zona")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(70)
        self.setProperty("ativa", False)

    def ativar(self, sim):
        self.setProperty("ativa", sim)
        self.style().unpolish(self)
        self.style().polish(self)


class LoteFFmpeg(Modulo):
    SUBPASTA = "SAIDA"          # pasta criada ao lado de cada vídeo
    VERBO = tr("Processar")         # texto do botão principal
    CHAVE_CONFIG = "lote"       # prefixo das opções salvas
    EXT_EXTRA = ()              # extensões além das de EXT_VIDEO que a aba aceita

    def verificar(self, entrada: Path) -> str | None:
        """Texto de erro se este arquivo não puder ser processado agora (ferramenta faltando etc.)."""
        return None

    # --- a aba filha implementa estes três
    def montar_opcoes(self, layout):
        """Coloca os controles de opção no layout (horizontal)."""

    def destino(self, entrada: Path) -> Path:
        raise NotImplementedError

    def comandos(self, ffmpeg: str, entrada: Path, saida: Path) -> list[tuple[str, list[str]]]:
        """Lista de (descrição, comando). Se um falhar, roda o próximo."""
        raise NotImplementedError

    # ------------------------------------------------------------------ tela
    def montar(self):
        self.execucao = None
        self.atual: Trabalho | None = None
        self.leitor = None
        self.pausado = True
        self.pastas_com_saida = set()
        self.setAcceptDrops(True)

        self.aviso = AvisoFerramentas(["ffmpeg"])
        self.aviso.mudou.connect(self._atualizar_botoes)
        self.layout_raiz.addWidget(self.aviso)

        self.zona = ZonaSoltar(tr("Arraste vídeos ou pastas para cá\n"
                                  "ou use os botões abaixo. O resultado vai para a subpasta {pasta} "
                                  "ao lado de cada vídeo.", pasta=self.SUBPASTA))
        btn_arq = QPushButton(tr("Escolher vídeos…"))
        btn_arq.clicked.connect(self._escolher_arquivos)
        btn_pasta = QPushButton(tr("Escolher pasta…"))
        btn_pasta.clicked.connect(self._escolher_pasta)
        linha_btn = QHBoxLayout()
        linha_btn.addWidget(btn_arq)
        linha_btn.addWidget(btn_pasta)
        linha_btn.addStretch()
        opcoes = QHBoxLayout()
        opcoes.setSpacing(16)
        self.montar_opcoes(opcoes)
        opcoes.addStretch()
        self.layout_raiz.addWidget(cartao(self.zona, linha_btn, opcoes))

        self.tabela = TabelaFila([(tr("ARQUIVO"), 0), (tr("PASTA"), 220)], chave=type(self).__name__.lower())
        self.tabela.doubleClicked.connect(self._abrir_item)
        self.tabela.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabela.customContextMenuRequested.connect(
            lambda pos: self.tabela.menu_contexto(pos, self._itens_menu))
        self.layout_raiz.addWidget(self.tabela, 1)
        QShortcut(QKeySequence.Delete, self.tabela, activated=self._remover)
        self.tabela.ao_limpar = self._limpar
        self.tabela.persistir(type(self).__name__.lower(), self._item_para_dict, self._item_de_dict)

        self.ck_abrir = QCheckBox(tr("Abrir pasta ao terminar"))
        self.ck_abrir.setChecked(bool(config.get("abrir_pasta_ao_terminar")))
        self.ck_abrir.toggled.connect(lambda v: config.set("abrir_pasta_ao_terminar", v))
        btn_limpar = QPushButton(tr("Limpar lista"))
        btn_limpar.clicked.connect(self._limpar)
        self.btn_iniciar = QPushButton(self.VERBO)
        self.btn_iniciar.setObjectName("primario")
        self.btn_iniciar.clicked.connect(self._iniciar_ou_parar)
        rod = QHBoxLayout()
        rod.addWidget(self.ck_abrir)
        rod.addStretch()
        rod.addWidget(btn_limpar)
        rod.addWidget(self.btn_iniciar)
        self.layout_raiz.addLayout(rod)
        self._restaurar_lista()

    @property
    def ffmpeg(self):
        return self.aviso.caminhos.get("ffmpeg")

    # ------------------------------------------------------- entrada de arquivos
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.zona.ativar(True)

    def dragLeaveEvent(self, e):
        self.zona.ativar(False)

    def dropEvent(self, e):
        self.zona.ativar(False)
        self.adicionar([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def _escolher_arquivos(self):
        extras = "".join(f" *{e}" for e in self.EXT_EXTRA)
        filtro = tr("Vídeos") + " (*.mp4 *.mov *.mkv *.webm *.avi *.mts *.m2ts *.m4v *.flv *.wmv *.mxf *.ts" + extras + ");;" + tr("Todos") + " (*.*)"
        arquivos, _ = QFileDialog.getOpenFileNames(self, tr("Escolha os vídeos"), config.get(f"{self.CHAVE_CONFIG}_ultima_pasta", ""), filtro)
        self.adicionar(arquivos)

    def _escolher_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, tr("Escolha a pasta com os vídeos"), config.get(f"{self.CHAVE_CONFIG}_ultima_pasta", ""))
        if pasta:
            self.adicionar([pasta])

    def adicionar(self, caminhos):
        ja = {t.entrada for t in self.tabela.itens}
        novos = []
        for c in caminhos:
            p = Path(c)
            if p.is_dir():
                novos += videos_da_pasta(p, self.SUBPASTA, self.EXT_EXTRA)
            elif p.is_file() and (eh_video(p, self.EXT_EXTRA) or len(caminhos) == 1):
                novos.append(p)
        for p in novos:
            if p in ja or p.parent.name.upper() == self.SUBPASTA:
                continue
            ja.add(p)
            self.tabela.adicionar(Trabalho(p), [p.name, str(p.parent)])
        if novos:
            config.set(f"{self.CHAVE_CONFIG}_ultima_pasta", str(novos[0].parent))
        elif caminhos:
            QMessageBox.information(self, self.NOME, tr("Nenhum vídeo encontrado aí."))
        self._atualizar_botoes()

    # ------------------------------------------------------------------ fila
    def _iniciar_ou_parar(self):
        if self.execucao:
            self.pausado = True
            self.atual.estado = "parado"
            self.execucao.parar()
        else:
            self.pausado = False
            for t in self.tabela.itens:
                if t.estado == "parado":
                    t.estado = "aguardando"
                    self.tabela.status(t, tr("Na fila"))
            self._proximo()
        self._atualizar_botoes()

    def _proximo(self):
        if self.execucao or self.pausado:
            return
        t = next((i for i in self.tabela.itens if i.estado == "aguardando"), None)
        if not t:
            self.pausado = True
            self._atualizar_botoes()
            if self.pastas_com_saida and self.ck_abrir.isChecked():
                for pasta in list(self.pastas_com_saida)[:3]:  # não abre dezenas de janelas
                    abrir_pasta(str(pasta))
            self.pastas_com_saida.clear()
            return
        if not t.entrada.exists():
            t.estado = "erro"
            t.erro = tr("O arquivo não existe mais.")
            self.tabela.status(t, tr("Arquivo sumiu"), "erro", dica=t.erro)
            self._proximo()
            return
        problema = self.verificar(t.entrada)
        if problema:
            t.estado = "erro"
            t.erro = problema
            self.tabela.status(t, tr("Erro: clique 2x"), "erro", dica=problema)
            self._proximo()
            return
        saida = nome_livre(self.destino(t.entrada))
        saida.parent.mkdir(parents=True, exist_ok=True)
        t.saida = saida
        try:
            t.tentativas = self.comandos(str(self.ffmpeg), t.entrada, saida)
        except Exception as e:  # ex.: .braw que o braw-decode não consegue abrir
            t.estado = "erro"
            t.erro = str(e)
            self.tabela.status(t, tr("Erro: clique 2x"), "erro", dica=t.erro)
            self._proximo()
            return
        t.estado = "rodando"
        self._rodar(t)

    def _rodar(self, t: Trabalho):
        descricao, cmd = t.tentativas.pop(0)
        self.atual = t
        self.leitor = LeitorProgresso()
        self.tabela.status(t, tr("Começando ({descricao})…", descricao=descricao))
        self.tabela.progresso(t, None)
        self.execucao = Execucao(cmd, self)
        self.execucao.linha.connect(self._linha)
        self.execucao.terminou.connect(self._terminou)
        self.execucao.iniciar()
        self._atualizar_botoes()

    def _linha(self, linha):
        if self.atual and self.leitor.ler(linha):
            p = self.leitor.percentual
            self.tabela.progresso(self.atual, p)
            vel = f" · {self.leitor.velocidade}" if self.leitor.velocidade else ""
            self.tabela.status(self.atual, f"{p:.0f}%{vel}")

    def _terminou(self, codigo):
        t, self.atual, self.execucao = self.atual, None, None
        if t is None or t not in self.tabela.itens:
            self._proximo()
            return
        if t.estado == "parado":
            _apagar(t.saida)
            self.tabela.progresso(t, 0)
            self.tabela.status(t, tr("Parado"), "parado")
        elif codigo == 0:
            t.estado = "ok"
            self.tabela.progresso(t, 100)
            self.tabela.status(t, tr("Pronto ✓"), "ok", dica=str(t.saida))
            self.pastas_com_saida.add(t.saida.parent)
        elif t.tentativas:
            _apagar(t.saida)
            self.tabela.status(t, tr("GPU falhou, usando a CPU…"))
            self._rodar(t)
            return
        else:
            _apagar(t.saida)
            t.estado = "erro"
            t.erro = self.leitor.erro()
            self.tabela.progresso(t, 0)
            self.tabela.status(t, tr("Erro: clique 2x"), "erro", dica=t.erro)
        self._proximo()

    def _atualizar_botoes(self):
        if self.execucao:
            self.btn_iniciar.setText(tr("Parar"))
            self.btn_iniciar.setEnabled(True)
        else:
            pendentes = any(t.estado in ("aguardando", "parado") for t in self.tabela.itens)
            self.btn_iniciar.setText(self.VERBO)
            self.btn_iniciar.setEnabled(pendentes and self.ffmpeg is not None)

    def _remover(self):
        self.tabela.remover_selecionados(lambda t: t is not self.atual)
        self._atualizar_botoes()

    def _limpar(self):
        self.tabela.limpar_confirmando(lambda t: t is not self.atual)
        self._atualizar_botoes()

    # --- lista guardada entre aberturas (nada recomeça sozinho)
    @staticmethod
    def _item_para_dict(t: Trabalho):
        return {"entrada": str(t.entrada), "estado": t.estado, "saida": str(t.saida) if t.saida else "", "erro": t.erro}

    @staticmethod
    def _item_de_dict(d):
        return Trabalho(Path(d["entrada"]), estado=d.get("estado", "parado"),
                        saida=Path(d["saida"]) if d.get("saida") else None, erro=d.get("erro", ""))

    def _restaurar_lista(self):
        for t in self.tabela.restaurar():
            if t.estado in ("aguardando", "rodando", "parado"):
                t.estado = "parado"
                self.tabela.progresso(t, 0)
                self.tabela.status(t, tr("Parado"), "parado")
        self._atualizar_botoes()

    def _itens_menu(self, itens):
        repetir = [t for t in itens if t.estado in ("erro", "parado", "ok") and t is not self.atual]
        return [
            (tr("Mostrar na pasta"), lambda: self._mostrar(itens), True),
            (tr("Copiar caminho"), lambda: QGuiApplication.clipboard().setText(
                "\n".join(str(t.saida if t.estado == "ok" and t.saida else t.entrada) for t in itens)), True),
            None,
            (tr("Tentar de novo"), lambda: self._repetir(repetir), bool(repetir)),
            (tr("Remover da lista"), self._remover, any(t is not self.atual for t in itens)),
        ]

    def _mostrar(self, itens):
        for t in itens:
            alvo = t.saida if t.estado == "ok" and t.saida and t.saida.exists() else t.entrada
            if alvo.exists():
                mostrar_no_explorer(str(alvo))
                return

    def _repetir(self, itens):
        for t in itens:
            t.estado = "aguardando"
            t.erro = ""
            self.tabela.progresso(t, 0)
            self.tabela.status(t, tr("Na fila"))
        self._atualizar_botoes()

    def _abrir_item(self, indice):
        t = self.tabela.itens[indice.row()]
        if t.estado == "erro":
            QMessageBox.warning(self, tr("Erro"), f"{t.entrada.name}\n\n{t.erro}")
        elif t.estado == "ok" and t.saida and t.saida.exists():
            mostrar_no_explorer(str(t.saida))
        elif t.entrada.exists():
            mostrar_no_explorer(str(t.entrada))

    def ocupado(self):
        return self.execucao is not None

    def ao_fechar(self):
        self.pausado = True
        if self.execucao:
            if self.atual:
                self.atual.estado = "parado"
            self.execucao.parar(esperar=True)
            if self.atual:
                _apagar(self.atual.saida)


def _apagar(caminho: Path | None):
    """Remove o arquivo pela metade deixado por uma conversão que falhou ou foi parada."""
    try:
        if caminho and caminho.exists():
            os.remove(caminho)
    except OSError:
        pass
