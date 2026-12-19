"""Roda programas externos (yt-dlp, ffmpeg, rclone) sem travar a tela e entrega a saída linha a linha."""

import subprocess
import sys

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from .ferramentas import sem_janela
from .idioma import tr


_LIMITE = 96 * 1024 * 1024   # máximo de bytes parados entre os dois programas
_BLOCO = 8 * 1024 * 1024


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
            # Não usamos setStandardOutputProcess: no Windows o ffmpeg nunca recebia o "fim dos dados" e
            # travava no fim. Repassamos os bytes aqui, com limite de memória (frames 4K têm ~33 MB cada).
            self._produtor.setStandardErrorFile(QProcess.nullDevice())
            self._produtor.setReadBufferSize(_LIMITE)
            self._produtor.readyReadStandardOutput.connect(self._bombear)
            self._produtor.finished.connect(self._bombear)
            self._p.bytesWritten.connect(self._bombear)
            self._cmd_produtor = produtor

    def _bombear(self, *_):
        """Passa do produtor (braw-decode) para a entrada do ffmpeg, sem encher a memória."""
        prod = self._produtor
        if prod is None or self._acabou or self._p.state() == QProcess.NotRunning:
            return
        while prod.bytesAvailable() and self._p.bytesToWrite() < _LIMITE:
            self._p.write(prod.read(_BLOCO))
        if prod.state() == QProcess.NotRunning and not prod.bytesAvailable():
            self._p.closeWriteChannel()  # avisa o ffmpeg que acabaram os dados

    def iniciar(self):
        if self._produtor:
            self._p.start(self.comando[0], self.comando[1:])
            self._produtor.start(self._cmd_produtor[0], self._cmd_produtor[1:])
            return  # a entrada do ffmpeg fica aberta até o produtor terminar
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
        if self._produtor and self._produtor.state() != QProcess.NotRunning:
            self._produtor.kill()  # o ffmpeg acabou (ou deu erro): o braw-decode não deve continuar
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
