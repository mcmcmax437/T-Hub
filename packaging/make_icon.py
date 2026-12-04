"""Рисует иконку приложения (бумажный самолётик + ветки версий) → tgvc/gui/icon.png и packaging/icon.ico."""

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

ROOT = Path(__file__).resolve().parents[1]
S = 512


def draw() -> QImage:
    img = QImage(S, S, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)

    # фон: скруглённый квадрат с градиентом
    g = QLinearGradient(0, 0, S, S)
    g.setColorAt(0, QColor("#37AEE2"))
    g.setColorAt(1, QColor("#1E66C8"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(16, 16, S - 32, S - 32), 110, 110)

    # ветки версий (линии и узлы) в нижней левой части
    pen = QPen(QColor(255, 255, 255, 200), 22, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawLine(QPointF(130, 400), QPointF(130, 250))
    path = QPainterPath(QPointF(130, 330))
    path.cubicTo(QPointF(130, 290), QPointF(200, 300), QPointF(220, 250))
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    for x, y in ((130, 400), (130, 250), (220, 250)):
        p.drawEllipse(QPointF(x, y), 26, 26)

    # бумажный самолётик
    plane = QPainterPath()
    plane.moveTo(410, 110)
    plane.lineTo(170, 215)
    plane.lineTo(255, 255)
    plane.lineTo(410, 110)
    plane.moveTo(410, 110)
    plane.lineTo(255, 255)
    plane.lineTo(300, 360)
    plane.closeSubpath()
    p.setBrush(QColor("white"))
    p.drawPath(plane)
    fold = QPainterPath()
    fold.moveTo(410, 110)
    fold.lineTo(255, 255)
    fold.lineTo(268, 300)
    fold.closeSubpath()
    p.setBrush(QColor(210, 230, 250))
    p.drawPath(fold)
    p.end()
    return img


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    img = draw()
    png = ROOT / "tgvc" / "gui" / "icon.png"
    img.save(str(png))
    from PIL import Image
    Image.open(png).save(ROOT / "packaging" / "icon.ico",
                         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok:", png)
