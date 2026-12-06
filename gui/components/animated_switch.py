from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, Signal, QRectF, Property
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QWidget

class AnimatedSwitch(QWidget):

    toggled = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)

        self.setFixedSize(48, 26)
        self.setCursor(Qt.PointingHandCursor)

        self._checked = bool(checked)
        self._offset = 1.0 if checked else 0.0

        self.animation = QPropertyAnimation(
            self, b"offset", self
        )

        self.animation.setDuration(160)
        self.animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

    def get_offset(self):
        return self._offset

    def set_offset(self, value):
        self._offset = value
        self.update()

    offset = Property(
        float,
        get_offset,
        set_offset
    )

    def setChecked(self, checked):
        self._checked = bool(checked)

        self.animation.stop()
        self.animation.setStartValue(self._offset)
        self.animation.setEndValue(
            1.0 if self._checked else 0.0
        )
        self.animation.start()

    def isChecked(self):
        return self._checked

    def mousePressEvent(self, event):

        if event.button() == Qt.LeftButton:

            self.setChecked(not self._checked)
            self.toggled.emit(self._checked)

            event.accept()
            return

        super().mousePressEvent(event)

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        # Arka plan
        track_color = (
            QColor("#8057D8")
            if self._checked
            else QColor("#51446F")
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)

        painter.drawRoundedRect(
            QRectF(1, 1, 46, 24),
            12, 12
        )

        # Hareket eden yuvarlak düğme
        knob_size = 18

        x = 3 + self._offset * 24
        y = 4

        painter.setBrush(QColor("#F0EDF8"))

        painter.drawEllipse(
            QRectF(x, y, knob_size, knob_size)
        )

        painter.end()