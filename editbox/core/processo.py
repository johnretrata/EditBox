"""Roda programas externos (yt-dlp, ffmpeg, rclone) sem travar a tela e entrega a saída linha a linha."""

import subprocess
import sys

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from .ferramentas import sem_janela
from .idioma import tr


class Execucao(QObject):
    linha = Signal(str)
    terminou = Signal(int)   # código de saída (-1 se nem abriu)

    def __init__(self, comando: list[str], parent=None):
        super().__init__(parent)
        self.comando = comando
        self.cancelado = False
        self._buffer = ""
        self._p = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUTF8", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        self._p.setProcessEnvironment(env)
        self._p.setProcessChannelMode(QProcess.MergedChannels)
        self._p.readyReadStandardOutput.connect(self._ler)
        self._p.finished.connect(self._fim)
        self._p.errorOccurred.connect(self._erro)
        self._acabou = False
        self._produtor = None
        produtor = getattr(comando, "produtor", None)  # comando com pipe (ex.: braw-decode | ffmpeg)
        if produtor:
            self._produtor = QProcess(self)
            self._produtor.setStandardOutputProcess(self._p)
            self._produtor.setStandardErrorFile(QProcess.nullDevice())
            self._cmd_produtor = produtor

    def iniciar(self):
        if self._produtor:
            self._p.start(self.comando[0], self.comando[1:])
            self._produtor.start(self._cmd_produtor[0], self._cmd_produtor[1:])
            return
        self._p.start(self.comando[0], self.comando[1:])
        self._p.closeWriteChannel()  # nenhum programa fica esperando resposta no teclado

    def _ler(self):
        self._buffer += bytes(self._p.readAllStandardOutput()).decode("utf-8", "replace")
        *linhas, self._buffer = self._buffer.replace("\r", "\n").split("\n")
        for l in linhas:
            if l.strip():
                self.linha.emit(l)

    def _fim(self, codigo, _status=None):
        if self._acabou:
            return
        self._acabou = True
        self._ler()
        if self._buffer.strip():
            self.linha.emit(self._buffer)
        self.terminou.emit(codigo if not self.cancelado else -2)

    def _erro(self, erro):
        if erro == QProcess.FailedToStart and not self._acabou:
            self._acabou = True
            self.linha.emit(tr("Não foi possível abrir {programa}", programa=self.comando[0]))
            self.terminou.emit(-1)

    def rodando(self) -> bool:
        return self._p.state() != QProcess.NotRunning

    def parar(self, esperar=False):
        """Mata o processo e os filhos dele (o yt-dlp.exe abre um processo filho no Windows)."""
        self.cancelado = True
        if self._produtor and self._produtor.state() != QProcess.NotRunning:
            self._produtor.kill()
        if not self.rodando():
            return
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self._p.processId())],
                           capture_output=True, creationflags=sem_janela())
        else:
            self._p.kill()
        if esperar:
            self._p.waitForFinished(3000)
