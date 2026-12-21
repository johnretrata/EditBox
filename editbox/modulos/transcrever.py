"""Aba Transcrever: versão visual do TRANSCREVER.BAT (faster-whisper), com legenda SRT para o Premiere."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QVBoxLayout,
)

from ..core import tema, whisper
from ..core.config import config
from ..core.processo import Execucao
from ..core.ytdlp import comando_para_transcrever, corrigir_link, ler_linha as ler_linha_ytdlp, parece_link, partes_status
from .base import AvisoFerramentas, Modulo, cartao, rotulo
from .fila import TabelaFila, abrir_pasta, mostrar_no_explorer
from .lote import ZonaSoltar
from ..core.idioma import tr

COL_ARQUIVO = 0


@dataclass
class Item:
    origem: str                     # caminho do arquivo ou link
    link: bool = False
    arquivo: Path | None = None     # o que vai ser transcrito (no caso de link, o vídeo baixado)
    estado: str = "aguardando"      # aguardando, rodando, ok, erro, parado
    fase: str = ""                  # "baixando" ou "transcrevendo"
    dispositivo: str = "auto"
    duracao: float = 0.0
    gerados: list = field(default_factory=list)
    registro: list = field(default_factory=list)
    erro: str = ""


class _InstalaMotor(QThread):
    progresso = Signal(str)
    terminou = Signal(str)  # erro ou ""

    def run(self):
        try:
            whisper.instalar_motor(self.progresso.emit)
            self.terminou.emit("")
        except Exception as e:
            self.terminou.emit(str(e))


class AvisoMotor(QFrame):
    """Faixa que aparece enquanto o motor do Whisper não está instalado."""

    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("aviso")
        la = QHBoxLayout(self)
        la.setContentsMargins(14, 10, 14, 10)
        self.txt = QLabel()
        self.txt.setWordWrap(True)
        self.btn = QPushButton(tr("Instalar motor"))
        self.btn.setObjectName("primario")
        self.btn.clicked.connect(self._instalar)
        la.addWidget(self.txt, 1)
        la.addWidget(self.btn)
        self._thread = None
        self.checar()

    def checar(self) -> bool:
        pronto = whisper.motor_pronto()
        if not pronto:
            self.txt.setText(tr("<b>Falta o motor de transcrição (Whisper).</b> Ele é instalado só na primeira vez, "
                                "dentro da pasta do EditBox ({tamanho}). "
                                "Os modelos são baixados quando você usar cada um.", tamanho=whisper.tamanho_estimado()))
        self.setVisible(not pronto)
        return pronto

    def instalando(self) -> bool:
        return self._thread is not None

    def _instalar(self):
        self.btn.setEnabled(False)
        self.txt.setText(tr("Começando…"))
        self._thread = _InstalaMotor()
        self._thread.progresso.connect(self.txt.setText)
        self._thread.terminou.connect(self._pronto)
        self._thread.start()

    def _pronto(self, erro):
        self._thread = None
        self.btn.setEnabled(True)
        if erro:
            self.btn.setText(tr("Tentar de novo"))
            self.txt.setText(tr("<b>A instalação não deu certo.</b> Verifique a internet ou o antivírus e tente de novo.")
                             + f"<br><small>{_escapar(erro[-300:])}</small>")
            self.setVisible(True)
        else:
            self.checar()
        self.mudou.emit()


def _escapar(texto):
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")


class Transcrever(Modulo):
    NOME = tr("Transcrever")
    ICONE = "transcrever"
    DESCRICAO = (tr("Transforma a fala de vídeos e áudios em texto com o Whisper: legenda SRT para o Premiere, "
                 "texto com tempos e projeto do LosslessCut. Os arquivos ficam na mesma pasta do vídeo."))

    def montar(self):
        self.execucao: Execucao | None = None
        self.atual: Item | None = None
        self.pausado = True
        self.pastas_com_saida = set()
        self.setAcceptDrops(True)

        self.aviso_motor = AvisoMotor()
        self.aviso_motor.mudou.connect(self._atualizar_botoes)
        self.layout_raiz.addWidget(self.aviso_motor)
        self.aviso_links = AvisoFerramentas(["yt-dlp", "ffmpeg"])
        self.aviso_links.setVisible(False)  # só aparece se a pessoa colar um link
        self.layout_raiz.addWidget(self.aviso_links)

        # Entrada
        self.zona = ZonaSoltar(tr("Arraste vídeos, áudios ou pastas para cá"))
        self.zona.setMinimumHeight(56)
        btn_arq = QPushButton(tr("Escolher arquivos…"))
        btn_arq.clicked.connect(self._escolher_arquivos)
        btn_pasta = QPushButton(tr("Escolher pasta…"))
        btn_pasta.clicked.connect(self._escolher_pasta)
        self.ed_link = QLineEdit()
        self.ed_link.setPlaceholderText(tr("ou cole um link (YouTube, Instagram…) e tecle Enter"))
        self.ed_link.returnPressed.connect(self._adicionar_link)
        btn_colar = QPushButton(tr("Colar link"))
        btn_colar.clicked.connect(self._colar)
        linha = QHBoxLayout()
        linha.addWidget(btn_arq)
        linha.addWidget(btn_pasta)
        linha.addSpacing(8)
        linha.addWidget(self.ed_link, 1)
        linha.addWidget(btn_colar)

        # Opções
        self.cb_modelo = QComboBox()
        for chave, nome in whisper.MODELOS.items():
            self.cb_modelo.addItem(nome, chave)
        self._selecionar(self.cb_modelo, config.get("transcrever_modelo", whisper.MODELO_PADRAO))
        self.cb_modelo.setToolTip(tr("O modelo é baixado na primeira vez que for usado.\n"
                                  "Com placa NVIDIA, até o Pesado fica rápido."))
        self.cb_modelo.currentIndexChanged.connect(lambda: config.set("transcrever_modelo", self.cb_modelo.currentData()))
        self.cb_idioma = QComboBox()
        for chave, nome in whisper.IDIOMAS.items():
            self.cb_idioma.addItem(nome, chave)
        self._selecionar(self.cb_idioma, config.get("transcrever_idioma", "pt"))
        self.cb_idioma.setToolTip(tr("Escolher o idioma deixa mais preciso.\nUse “Detectar sozinho” se tiver vídeos em línguas diferentes."))
        self.cb_idioma.currentIndexChanged.connect(lambda: config.set("transcrever_idioma", self.cb_idioma.currentData()))

        escolhidos = config.get("transcrever_formatos", whisper.FORMATOS_PADRAO)
        self.ck_formatos = {}
        linha_fmt = QHBoxLayout()
        linha_fmt.setSpacing(14)
        for chave, (nome, dica) in whisper.FORMATOS.items():
            ck = QCheckBox(nome)
            ck.setToolTip(dica)
            ck.setChecked(chave in escolhidos)
            ck.toggled.connect(self._salvar_formatos)
            self.ck_formatos[chave] = ck
            linha_fmt.addWidget(ck)
        linha_fmt.addStretch()

        opcoes = QHBoxLayout()
        opcoes.setSpacing(16)
        for titulo, w in ((tr("MODELO"), self.cb_modelo), (tr("IDIOMA DA FALA"), self.cb_idioma)):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(rotulo(titulo))
            col.addWidget(w)
            opcoes.addLayout(col)
        opcoes.addStretch()
        gerar = QVBoxLayout()
        gerar.setSpacing(6)
        gerar.addWidget(rotulo(tr("GERAR")))
        gerar.addLayout(linha_fmt)
        self.layout_raiz.addWidget(cartao(self.zona, linha, opcoes, gerar))

        # Fila
        self.tabela = TabelaFila([(tr("ARQUIVO"), 0), (tr("DURAÇÃO"), 90)], chave="transcrever")
        self.tabela.doubleClicked.connect(self._abrir_item)
        self.tabela.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabela.customContextMenuRequested.connect(
            lambda pos: self.tabela.menu_contexto(pos, self._itens_menu))
        self.layout_raiz.addWidget(self.tabela, 1)
        QShortcut(QKeySequence.Delete, self.tabela, activated=self._remover)
        self.tabela.ao_limpar = self._limpar
        self.tabela.persistir("transcrever", self._item_para_dict, self._item_de_dict)

        # Rodapé
        self.ck_abrir = QCheckBox(tr("Abrir pasta ao terminar"))
        self.ck_abrir.setChecked(bool(config.get("abrir_pasta_ao_terminar")))
        self.ck_abrir.toggled.connect(lambda v: config.set("abrir_pasta_ao_terminar", v))
        btn_limpar = QPushButton(tr("Limpar lista"))
        btn_limpar.clicked.connect(self._limpar)
        self.btn_iniciar = QPushButton(tr("Transcrever"))
        self.btn_iniciar.setObjectName("primario")
        self.btn_iniciar.clicked.connect(self._iniciar_ou_parar)
        rod = QHBoxLayout()
        rod.addWidget(self.ck_abrir)
        rod.addStretch()
        rod.addWidget(btn_limpar)
        rod.addWidget(self.btn_iniciar)
        self.layout_raiz.addLayout(rod)
        self._restaurar_lista()

    @staticmethod
    def _selecionar(combo, valor):
        i = combo.findData(valor)
        if i >= 0:
            combo.setCurrentIndex(i)

    def _salvar_formatos(self):
        config.set("transcrever_formatos", self.formatos())
        self._atualizar_botoes()

    def formatos(self):
        return [k for k, ck in self.ck_formatos.items() if ck.isChecked()]

    # ------------------------------------------------------- entrada
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()
            self.zona.ativar(True)

    def dragLeaveEvent(self, e):
        self.zona.ativar(False)

    def dropEvent(self, e):
        self.zona.ativar(False)
        urls = e.mimeData().urls()
        locais = [u.toLocalFile() for u in urls if u.isLocalFile()]
        if locais:
            self.adicionar(locais)
        else:  # link arrastado do navegador
            self.ed_link.setText(" ".join(u.toString() for u in urls) or e.mimeData().text())
            self._adicionar_link()

    def _escolher_arquivos(self):
        exts = " ".join(f"*{e}" for e in whisper.EXT_MIDIA)
        arquivos, _ = QFileDialog.getOpenFileNames(self, tr("Escolha vídeos ou áudios"),
                                                   config.get("transcrever_ultima_pasta", ""),
                                                   tr("Vídeos e áudios") + f" ({exts});;" + tr("Todos") + " (*.*)")
        self.adicionar(arquivos)

    def _escolher_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, tr("Escolha a pasta"), config.get("transcrever_ultima_pasta", ""))
        if pasta:
            self.adicionar([pasta])

    def adicionar(self, caminhos):
        ja = {i.arquivo for i in self.tabela.itens if not i.link}
        novos = []
        for c in caminhos:
            p = Path(c)
            if p.is_dir():
                novos += whisper.midias_da_pasta(p)
            elif p.is_file() and (whisper.eh_midia(p) or len(caminhos) == 1):
                novos.append(p)
        for p in novos:
            if p in ja:
                continue
            ja.add(p)
            self.tabela.adicionar(Item(str(p), arquivo=p), [p.name, ""])
            self.tabela.texto(self.tabela.itens[-1], COL_ARQUIVO, p.name, dica=str(p))
        if novos:
            config.set("transcrever_ultima_pasta", str(novos[0].parent))
        elif caminhos:
            QMessageBox.information(self, self.NOME, tr("Nenhum vídeo ou áudio encontrado aí."))
        self._atualizar_botoes()

    def _colar(self):
        texto = QGuiApplication.clipboard().text().strip()
        if texto:
            self.ed_link.setText(texto.replace("\n", " "))
            self._adicionar_link()

    def _adicionar_link(self):
        partes = self.ed_link.text().split()
        links = [l for l in (corrigir_link(p) for p in partes) if parece_link(l)]
        if not links:
            # pode ser um caminho de arquivo colado (como no .bat)
            caminho = self.ed_link.text().strip().strip('"')
            if caminho and Path(caminho).exists():
                self.ed_link.clear()
                self.adicionar([caminho])
                return
            self.ed_link.setStyleSheet(f"border-color: {tema.ERRO};")
            return
        self.ed_link.setStyleSheet("")
        if not self.aviso_links.checar():  # falta yt-dlp/ffmpeg: a faixa amarela aparece com o botão
            return
        for link in links:
            self.tabela.adicionar(Item(link, link=True), [link, ""])
        self.ed_link.clear()
        self._atualizar_botoes()

    # ------------------------------------------------------------------ fila
    def _iniciar_ou_parar(self):
        if self.execucao:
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

    def _proximo(self):
        if self.execucao or self.pausado:
            return
        item = next((i for i in self.tabela.itens if i.estado == "aguardando"), None)
        if not item:
            self.pausado = True
            self._atualizar_botoes()
            if self.pastas_com_saida and self.ck_abrir.isChecked():
                for pasta in list(self.pastas_com_saida)[:3]:
                    abrir_pasta(str(pasta))
            self.pastas_com_saida.clear()
            return
        item.estado = "rodando"
        item.registro.clear()
        item.dispositivo = "auto"
        if item.link and not (item.arquivo and item.arquivo.exists()):
            self._baixar(item)
        elif item.arquivo and item.arquivo.exists():
            self._transcrever(item)
        else:
            self._falhou(item, tr("O arquivo não existe mais."))
            self._proximo()

    def _pasta_links(self) -> Path:
        pasta = Path(config.get("pasta_saida")) / "TRANSCRICOES"
        pasta.mkdir(parents=True, exist_ok=True)
        return pasta

    def _baixar(self, item: Item):
        ytdlp, ffmpeg = self.aviso_links.caminhos.get("yt-dlp"), self.aviso_links.caminhos.get("ffmpeg")
        if not ytdlp:
            self._falhou(item, tr("Falta o yt-dlp para baixar links."))
            self._proximo()
            return
        item.fase = "baixando"
        cmd = comando_para_transcrever(item.origem, str(ytdlp), str(self._pasta_links()), str(ffmpeg) if ffmpeg else None)
        self._rodar(item, cmd, tr("Baixando o vídeo…"))

    def _transcrever(self, item: Item):
        item.fase = "transcrevendo"
        cmd = whisper.montar_comando(item.arquivo, item.arquivo.parent, self.cb_modelo.currentData(),
                                     self.cb_idioma.currentData(), self.formatos(), item.dispositivo)
        texto = tr("Recomeçando na CPU…") if item.dispositivo == "cpu" else tr("Preparando…")
        self._rodar(item, cmd, texto)

    def _rodar(self, item: Item, cmd, texto):
        self.atual = item
        self.tabela.status(item, texto)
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
        item.registro = (item.registro + [linha])[-40:]
        if item.fase == "baixando":
            ev = ler_linha_ytdlp(linha)
            if ev.tipo == "titulo":
                self.tabela.texto(item, COL_ARQUIVO, ev.valor, dica=item.origem)
            elif ev.tipo == "progresso":
                if ev.percentual is not None:
                    self.tabela.progresso(item, ev.percentual)
                partes = partes_status(ev)
                self.tabela.status(item, " · ".join(partes) if partes else tr("Baixando…"))
            elif ev.tipo == "arquivo":
                item.arquivo = Path(ev.valor)
            elif ev.tipo == "erro":
                item.erro = ev.valor
            return

        ev = whisper.ler_linha(linha)
        tipo = ev.get("t")
        if tipo == "fase":
            self.tabela.progresso(item, None)
            self.tabela.status(item, tr(ev["v"]))
        elif tipo == "download":
            self.tabela.progresso(item, ev["v"])
            partes = [tr("Baixando o modelo… {p}%", p=ev["v"])]
            if ev.get("tam"):
                partes.append(ev["tam"])
            self.tabela.status(item, " · ".join(partes))
        elif tipo == "motor":
            item.registro.append(f"Motor: {ev['v']}")
            self.tabela.status(item, tr("Transcrevendo ({motor})…", motor=tr(ev["v"])))
        elif tipo == "info":
            item.duracao = float(ev.get("duracao") or 0)
            self.tabela.texto(item, COL_ARQUIVO + 1, whisper.formatar_tempo(item.duracao))
        elif tipo == "prog" and item.duracao:
            pct = min(100.0, ev["pos"] / item.duracao * 100)
            self.tabela.progresso(item, pct)
            self.tabela.status(item, f"{pct:.0f}% · {ev['vel']}x")
        elif tipo == "aviso":
            self.tabela.status(item, tr("Placa falhou, usando a CPU…"))
            self.tabela.progresso(item, None)
        elif tipo == "fim":
            item.gerados = ev.get("arquivos", [])
        elif tipo == "erro":
            item.erro = ev["v"]
            if ev.get("codigo") == "modelo":
                item.erro = tr("Não foi possível baixar o modelo “{modelo}”. Verifique a internet e tente de novo.",
                               modelo=ev["modelo"]) + f"\n\n{ev.get('detalhe', '')}"

    def _terminou(self, codigo):
        item, self.atual, self.execucao = self.atual, None, None
        if item is None or item not in self.tabela.itens:
            self._proximo()
            return
        if item.estado == "parado":
            self.tabela.progresso(item, 0)
            self.tabela.status(item, tr("Parado"), "parado")
        elif item.fase == "baixando":
            if codigo == 0 and item.arquivo and item.arquivo.exists():
                self.tabela.texto(item, COL_ARQUIVO, item.arquivo.name, dica=str(item.arquivo))
                self._transcrever(item)
                return
            self._falhou(item, item.erro or tr("Não foi possível baixar o vídeo. Tente “Atualizar yt-dlp” na aba Baixar vídeo."))
        elif codigo == 0 and item.gerados:
            item.estado = "ok"
            self.tabela.progresso(item, 100)
            self.tabela.status(item, tr("Pronto ✓"), "ok", dica="\n".join(item.gerados))
            self.pastas_com_saida.add(item.arquivo.parent)
        elif item.dispositivo != "cpu" and _pode_ser_gpu(item, codigo):
            # O processo caiu de vez (ex.: DLL do cuDNN faltando derruba o Python). Plano B: CPU.
            item.dispositivo = "cpu"
            item.erro = ""
            self._transcrever(item)
            return
        else:
            self._falhou(item, item.erro or "\n".join(item.registro[-6:]) or tr("O motor terminou com erro."))
        self._proximo()

    def _falhou(self, item: Item, erro: str):
        item.estado = "erro"
        item.erro = erro
        self.tabela.progresso(item, 0)
        self.tabela.status(item, tr("Erro: clique 2x"), "erro", dica=erro)

    def _atualizar_botoes(self):
        if self.execucao:
            self.btn_iniciar.setText(tr("Parar"))
            self.btn_iniciar.setEnabled(True)
            return
        pendentes = any(i.estado in ("aguardando", "parado") for i in self.tabela.itens)
        self.btn_iniciar.setText(tr("Transcrever"))
        self.btn_iniciar.setEnabled(pendentes and whisper.motor_pronto() and bool(self.formatos()))

    def _remover(self):
        self.tabela.remover_selecionados(lambda i: i is not self.atual)
        self._atualizar_botoes()

    def _limpar(self):
        self.tabela.limpar_confirmando(lambda i: i is not self.atual)
        self._atualizar_botoes()

    # --- lista guardada entre aberturas (nada recomeça sozinho)
    @staticmethod
    def _item_para_dict(i: Item):
        return {"origem": i.origem, "link": i.link, "arquivo": str(i.arquivo) if i.arquivo else "",
                "estado": i.estado, "dispositivo": i.dispositivo, "duracao": i.duracao,
                "gerados": [str(g) for g in i.gerados], "erro": i.erro}

    @staticmethod
    def _item_de_dict(d):
        return Item(d["origem"], link=bool(d.get("link")), arquivo=Path(d["arquivo"]) if d.get("arquivo") else None,
                    estado=d.get("estado", "parado"), dispositivo=d.get("dispositivo", "auto"),
                    duracao=float(d.get("duracao", 0)), gerados=list(d.get("gerados", [])), erro=d.get("erro", ""))

    def _restaurar_lista(self):
        for i in self.tabela.restaurar():
            if i.estado in ("aguardando", "rodando", "parado"):
                i.estado = "parado"
                i.fase = ""
                self.tabela.progresso(i, 0)
                self.tabela.status(i, tr("Parado"), "parado")
        self._atualizar_botoes()

    def _itens_menu(self, itens):
        repetir = [i for i in itens if i.estado in ("erro", "parado", "ok") and i is not self.atual]
        return [
            (tr("Mostrar na pasta"), lambda: self._mostrar(itens), True),
            (tr("Copiar caminho"), lambda: QGuiApplication.clipboard().setText(
                "\n".join(i.origem for i in itens)), True),
            None,
            (tr("Tentar de novo"), lambda: self._repetir(repetir), bool(repetir)),
            (tr("Remover da lista"), self._remover, any(i is not self.atual for i in itens)),
        ]

    def _mostrar(self, itens):
        for item in itens:
            if item.gerados and os.path.exists(item.gerados[0]):
                return mostrar_no_explorer(item.gerados[0])
            if item.arquivo and item.arquivo.exists():
                return mostrar_no_explorer(str(item.arquivo))

    def _repetir(self, itens):
        for i in itens:
            i.estado = "aguardando"
            i.erro = ""
            self.tabela.progresso(i, 0)
            self.tabela.status(i, tr("Na fila"))
        self._atualizar_botoes()

    def _abrir_item(self, indice):
        item = self.tabela.itens[indice.row()]
        if item.estado == "erro":
            QMessageBox.warning(self, tr("Erro na transcrição"), f"{item.origem}\n\n{item.erro}")
        elif item.gerados and os.path.exists(item.gerados[0]):
            mostrar_no_explorer(item.gerados[0])
        elif item.arquivo and item.arquivo.exists():
            mostrar_no_explorer(str(item.arquivo))

    def ocupado(self):
        return self.execucao is not None or self.aviso_motor.instalando()

    def ao_fechar(self):
        self.pausado = True
        if self.execucao:
            if self.atual:
                self.atual.estado = "parado"
            self.execucao.parar(esperar=True)


def _pode_ser_gpu(item: Item, codigo: int) -> bool:
    """Vale tentar na CPU? Só se o motor caiu sem um erro 'normal' (arquivo inválido etc.) ou se usava a GPU."""
    if any("Motor: GPU" in l for l in item.registro):
        return True
    return codigo not in (0, 1)  # 1 = erro tratado pelo motor; outros = queda (ex.: 0xC0000409)
