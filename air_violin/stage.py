"""Qt draws the virtual instrument from live performance snapshots."""

from math import atan2, degrees, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .instrument import SILENCE, STRINGS


GOLD = QColor("#efbc79")
SOFT = QColor("#c6afa4")


def line(p, a, b, color, width=1.0):
    p.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(*a), QPointF(*b))


def path(points):
    p = QPainterPath(QPointF(*points[0]))
    for x in points[1:]:
        p.cubicTo(*x)
    p.closeSubpath()
    return p


def note_positions():
    return tuple(480 * (1 - 2 ** (-n / 12)) for n in (2, 4, 5, 7, 12, 19))


class Stage(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(470, 310)
        self.setAccessibleName("Virtual violin and active strings")
        self.frame = None
        self.performance = SILENCE
        self.calibration = None
        self.mirror = True
        self.reduced = False
        self.when = 0.0
        self.trail = []
        self.stamps = []

    def present(self, frame, performance, calibration, mirror, reduced, now):
        self.frame, self.performance, self.calibration = frame, performance, calibration
        self.mirror, self.reduced, self.when = mirror, reduced, now
        self.trail.extend([performance.stroke] if performance.voices and not reduced else [])
        self.trail = self.trail[-7:] if performance.voices and not reduced else []
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        background = QRadialGradient(QPointF(w * .54, h * .47), w * .67)
        background.setColorAt(0, QColor("#322027"))
        background.setColorAt(.62, QColor("#17111a"))
        background.setColorAt(1, QColor("#0d0a12"))
        p.fillRect(self.rect(), background)
        p.setPen(SOFT)
        p.drawText(24, 31, "THE INSTRUMENT")
        active = {v.string: v for v in self.performance.voices}
        for i, s in enumerate(STRINGS):
            p.setPen(GOLD if i in active else SOFT)
            p.drawText(25 + i * 32, h - 22, s)
        scale = min(w / 835, h / 405)
        origin = QPointF(w * .5, h * .50)
        angle = 0.
        obs = self.frame.observation if self.frame else None
        if obs and self.calibration:
            a = obs.body.screen(self.calibration.nut, self.mirror)
            b = obs.body.screen(self.calibration.bridge, self.mirror)
            dx, dy = (b.x - a.x) * w, (b.y - a.y) * h
            # Keep the full body visible on stage; camera preview carries exact alignment.
            origin += QPointF(max(-w * .09, min(w * .09, (a.x + b.x - 1) * w * .2)),
                              max(-h * .08, min(h * .08, (a.y + b.y - 1) * h * .18)))
            angle = max(-28., min(28., degrees(atan2(dy, abs(dx) or .01))))
        p.translate(origin)
        p.scale(scale, scale)
        p.rotate(angle)
        p.translate(-373, 0)
        self.draw(p, active)

    def draw(self, p, active):
        body = path([(314, 0), (290, -38, 330, -92, 387, -89),
                     (430, -88, 423, -49, 463, -49), (497, -49, 515, -111, 560, -112),
                     (691, -142, 752, -74, 758, 0), (752, 74, 691, 142, 560, 112),
                     (515, 111, 497, 49, 463, 49), (423, 49, 430, 88, 387, 89),
                     (330, 92, 290, 38, 314, 0)])
        wood = QLinearGradient(340, -105, 665, 113)
        for offset, shade in ((0., "#f0ad65"), (.30, "#a44d2b"), (.72, "#713222"), (1., "#d1844e")):
            wood.setColorAt(offset, QColor(shade))
        p.setBrush(wood)
        p.setPen(QPen(QColor("#f0b172"), 3.5))
        p.drawPath(body)
        p.save()
        p.setClipPath(body)
        for y in range(-110, 115, 6):
            trail = QPainterPath(QPointF(310, y))
            trail.cubicTo(440, y + 6 * sin(y), 560, y - 4, 765, y + 7)
            p.setPen(QPen(QColor(255, 202, 144, 16 + y % 4 * 8), 1.1))
            p.drawPath(trail)
        p.restore()
        p.setBrush(QColor("#26181c"))
        p.setPen(QPen(QColor("#36242a"), 2))
        p.drawEllipse(QRectF(639, 48, 96, 44))
        p.drawPath(path([(527, -6), (558, -33, 603, -29, 691, -8),
                         (706, -7, 706, 7, 691, 8), (603, 29, 558, 33, 527, 6),
                         (523, 3, 523, -3, 527, -6)]))
        p.setBrush(QColor("#412621"))
        p.drawRoundedRect(QRectF(-52, -15, 98, 30), 11, 11)
        for x, y in ((-37, -23), (-20, 18), (-6, -22), (9, 18)):
            p.drawEllipse(QRectF(x, y, 14, 13))
        p.setBrush(QColor("#221c25"))
        p.setPen(QPen(QColor("#4c363b"), 2))
        p.drawPath(path([(0, -11), (124, -12, 300, -24, 391, -24),
                         (399, -17, 399, 17, 391, 24), (300, 24, 124, 12, 0, 11),
                         (-7, 8, -7, -8, 0, -11)]))
        for y in (-40, 40):
            s = QPainterPath(QPointF(496, y - 13))
            s.cubicTo(479, y - 27, 499, y + 20, 481, y + 12)
            p.setPen(QPen(QColor("#391f20"), 4))
            p.drawPath(s)
        for x in note_positions():
            line(p, (x, -15), (x, 15), "#715358", 0.85)
        line(p, (0, -13), (0, 13), "#e0cbb4", 3.)
        line(p, (480, -23), (480, 23), "#efbd8d", 6.)
        c = self.calibration
        stroke = self.performance.stroke / c.half_stroke if c else 0.
        for i in range(4):
            y = (i - 1.5) * 5.2
            lit = i in active
            vibration = (sin(self.when * 25) * self.performance.dynamic * 3.4) if lit and not self.reduced else 0.
            s = QPainterPath(QPointF(0, y))
            s.quadTo(242, y + vibration, 480, y * 1.48)
            s.lineTo(556, y * 1.8)
            p.setPen(QPen(GOLD if lit else QColor("#a5959a"), 2.3 if lit else 0.9))
            p.drawPath(s)
            if lit and active[i].finger >= 0:
                v = active[i]
                x = v.fraction * 480
                yy = y * (1 + .48 * v.fraction)
                p.setBrush(GOLD)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x, yy), 6., 6.)
                p.setPen(QColor("#fbdfc2"))
                p.drawText(QPointF(x - 4, yy - 10), str(v.finger + 1))
        if c and self.performance.confidence > 0:
            x = 455 + (self.performance.lane - sum(c.lanes) / 4) * 30
            center = 65 * stroke
            for index, previous in enumerate(self.trail[:-1]):
                y = 65 * previous / c.half_stroke
                line(p, (x - 12, y - 97), (x + 5, y + 98), QColor(241, 189, 130, 8 + 5 * index), 2.)
            line(p, (x - 12, center - 111), (x + 11, center + 109), "#e0a06e", 4.2)
            line(p, (x - 7, center - 104), (x + 16, center + 104), GOLD if active else SOFT, 1.4)
            if active:
                p.setBrush(GOLD)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x + 4, .5 * self.performance.lane), 4.2, 4.2)


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(230, 164)
        self.setAccessibleName("Local camera preview")
        self.frame = self.calibration = None
        self.mirror = True
        self.step = None

    def present(self, frame, calibration, mirror, step=None):
        self.frame, self.calibration, self.mirror, self.step = frame, calibration, mirror, step
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#100d17"))
        frame = self.frame
        image = frame.image if frame else None
        if image is None:
            p.setPen(SOFT)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       frame.message if frame and frame.message.startswith("Simulated") else "Waiting for camera preview")
            return
        ih, iw = image.shape[:2]
        factor = min(self.width() / iw, self.height() / ih)
        w, h = iw * factor, ih * factor
        rect = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        q = QImage(image.data, iw, ih, image.strides[0], QImage.Format.Format_BGR888)
        if self.mirror:
            p.save()
            p.translate(self.width(), 0)
            p.scale(-1, 1)
            p.drawImage(rect, q)
            p.restore()
        else:
            p.drawImage(rect, q)
        if frame.observation is None:
            return
        body = frame.observation.body

        def screen(pt):
            v = body.screen(pt, self.mirror)
            return rect.x() + v.x * w, rect.y() + v.y * h

        if self.calibration:
            c = self.calibration
            for s in range(4):
                line(p, screen(c.board_point(0, s)), screen(c.board_point(1, s)), GOLD, 1.)
        if self.step is not None:
            spot = frame.observation.fingers[0].tip if self.step <= 1 else frame.observation.bow
            p.setPen(QPen(GOLD, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(*screen(spot)), 8., 8.)
