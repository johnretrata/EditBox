"""Ícone e tela de abertura, desenhados por código (sem arquivos de imagem para manter)."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
)

from .. import APP_IDEALIZADOR, APP_NOME, APP_SLOGAN, APP_VERSAO
from . import tema
from .idioma import tr

COR_A = QColor("#3b82f6")
COR_B = QColor("#7c3aed")
COR_C = QColor("#db2777")


def _squircle(r: QRectF, k=0.235):
    """Quadrado 'superelíptico' (estilo ícone de app moderno)."""
    path = QPainterPath()
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    c = w * k
    path.moveTo(x + c, y)
    path.lineTo(x + w - c, y)
    path.cubicTo(x + w - c * 0.18, y, x + w, y + c * 0.18, x + w, y + c)
    path.lineTo(x + w, y + h - c)
    path.cubicTo(x + w, y + h - c * 0.18, x + w - c * 0.18, y + h, x + w - c, y + h)
    path.lineTo(x + c, y + h)
    path.cubicTo(x + c * 0.18, y + h, x, y + h - c * 0.18, x, y + h - c)
    path.lineTo(x, y + c)
    path.cubicTo(x, y + c * 0.18, x + c * 0.18, y, x + c, y)
    return path

def desenhar_icone(lado: int) -> QPixmap:
    pm = QPixmap(lado, lado)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = lado / 512.0
    p.scale(s, s)
    pequeno = lado <= 32

    base = QRectF(16, 16, 480, 480)
    forma = _squircle(base)

    # sombra suave embaixo

    # fundo em degradê azul -> violeta -> rosa
    g = QLinearGradient(QPointF(40, 20), QPointF(470, 500))
    g.setColorAt(0.0, QColor("#3b82f6"))
    g.setColorAt(0.55, QColor("#7c3aed"))
    g.setColorAt(1.0, QColor("#db2777"))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(forma)

    # brilho no canto superior esquerdo
    p.save()
    p.setClipPath(forma)
    brilho = QRadialGradient(QPointF(130, 90), 330)
    brilho.setColorAt(0, QColor(255, 255, 255, 80))
    brilho.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(brilho)
    p.drawRect(base)
    p.restore()

    # borda interna clarinha
    if not pequeno:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 50), 4))
        p.drawPath(_squircle(QRectF(18, 18, 476, 476)))

    branco = QColor(255, 255, 255)
    if pequeno:
        cy, r = 256, 120
    else:
        cy, r = 200, 80

    # play com cantos arredondados
    tri = QPainterPath()
    cx = 266
    tri.moveTo(cx - r * 0.82, cy - r)
    tri.lineTo(cx + r, cy)
    tri.lineTo(cx - r * 0.82, cy + r)
    tri.closeSubpath()
    if not pequeno:  # sombra do play
        p.save()
        p.translate(0, 10)
        p.setPen(QPen(QColor(40, 10, 90, 70), 44, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor(40, 10, 90, 70))
        p.drawPath(tri)
        p.restore()
    p.setPen(QPen(branco, 44, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(branco)
    p.drawPath(tri)

    # linha do tempo: 3 clipes + agulha
    if not pequeno:
        y, alt = 340, 34
        clipes = [(112, 104, 240), (228, 86, 205), (326, 74, 170)]
        for x, w, a in clipes:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, a))
            p.drawRoundedRect(QRectF(x, y, w, alt), 12, 12)
        # agulha (playhead)
        px = 290
        p.setBrush(QColor("#fde047"))
        p.drawRoundedRect(QRectF(px - 4, y - 20, 8, alt + 36), 4, 4)
        cab = QPainterPath()
        cab.moveTo(px - 15, y - 28); cab.lineTo(px + 15, y - 28); cab.lineTo(px, y - 11); cab.closeSubpath()
        p.setPen(QPen(QColor("#fde047"), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(cab)
    p.end()
    return pm


def icone_app() -> QIcon:
    ic = QIcon()
    for lado in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(desenhar_icone(lado))
    return ic


def tela_abertura(escala: float = 1.0) -> QPixmap:
    w, h = int(560 * escala), int(320 * escala)
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(escala, escala)
    p.setPen(QPen(QColor(tema.BORDA), 1))
    p.setBrush(QColor(tema.FUNDO))
    p.drawRoundedRect(QRectF(0.5, 0.5, 559, 319), 18, 18)
    cartao = QPainterPath()
    cartao.addRoundedRect(QRectF(0.5, 0.5, 559, 319), 18, 18)
    p.setClipPath(cartao)

    # faixa em degradê no topo
    grad = QLinearGradient(0, 0, 560, 0)
    grad.setColorAt(0, COR_A)
    grad.setColorAt(0.55, COR_B)
    grad.setColorAt(1, COR_C)
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRect(QRectF(0, 0, 560, 6))
    p.setClipping(False)

    p.drawPixmap(44, 78, desenhar_icone(112))

    def texto(x, y, t, tamanho, peso=QFont.Normal, cor=tema.TEXTO):
        f = QFont("Segoe UI")
        f.setPixelSize(tamanho)
        f.setWeight(peso)
        p.setFont(f)
        p.setPen(QColor(cor))
        p.drawText(QPointF(x, y), t)

    texto(184, 132, APP_NOME, 46, QFont.Bold)
    texto(186, 162, tr(APP_SLOGAN), 15, cor=tema.TEXTO_SUAVE)
    texto(186, 200, tr("Baixar · Converter · WAV · Google Drive · Transcrever"), 12, cor=tema.TEXTO_SUAVE)
    texto(44, 286, tr("idealizado por") + f" {APP_IDEALIZADOR}", 13, QFont.DemiBold, cor=tema.TEXTO)
    texto(440, 286, tr("versão {v}", v=APP_VERSAO), 12, cor=tema.TEXTO_SUAVE)
    p.end()
    return pm
