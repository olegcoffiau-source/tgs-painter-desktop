"""Reusable animated widgets."""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
    Property,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class Card(QFrame):
    def __init__(self, parent: Optional[QWidget] = None, sunken: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("CardSunken" if sunken else "Card")
        self.setFrameShape(QFrame.NoFrame)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        self._inner = layout

    def body(self) -> QVBoxLayout:
        return self._inner

    def add_shadow(self, enabled: bool = True) -> None:
        if enabled:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(24)
            shadow.setColor(QColor(0, 0, 0, 120))
            shadow.setOffset(0, 6)
            self.setGraphicsEffect(shadow)
        else:
            self.setGraphicsEffect(None)


class GradientPreview(QFrame):
    """A smooth animated horizontal gradient preview."""

    def __init__(
        self,
        colors: List[str],
        parent: Optional[QWidget] = None,
        animated: bool = True,
    ) -> None:
        super().__init__(parent)
        self._colors = [QColor(c) for c in colors] or [QColor("#7C4DFF")]
        self._phase: float = 0.0
        self._animation: Optional[QPropertyAnimation] = None
        self._animated = animated
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._start_animation()

    def set_colors(self, colors: List[str]) -> None:
        self._colors = [QColor(c) for c in colors] or [QColor("#7C4DFF")]
        self.update()

    def set_animated(self, animated: bool) -> None:
        if animated == self._animated:
            return
        self._animated = animated
        if animated:
            self._start_animation()
        else:
            self._stop_animation()

    def _get_phase(self) -> float:
        return self._phase

    def _set_phase(self, value: float) -> None:
        self._phase = value
        self.update()

    phase = Property(float, _get_phase, _set_phase)

    def _start_animation(self) -> None:
        if not self._animated:
            return
        self._animation = QPropertyAnimation(self, b"phase")
        self._animation.setDuration(4800)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setLoopCount(-1)
        self._animation.setEasingCurve(QEasingCurve.InOutSine)
        self._animation.start()

    def _stop_animation(self) -> None:
        if self._animation is not None:
            self._animation.stop()
            self._animation = None
        self._phase = 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect: QRect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), 14, 14)
        painter.setClipPath(path)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        count = max(1, len(self._colors))
        for index, color in enumerate(self._colors):
            position = 0.0 if count == 1 else index / (count - 1)
            position = (position + self._phase) % 1.0
            grad.setColorAt(position, color)
        if count == 1:
            grad.setColorAt(1.0, self._colors[0])
        painter.fillPath(path, QBrush(grad))


class SwatchButton(QPushButton):
    def __init__(self, color_hex: str, label: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color = QColor(color_hex)
        self._label = label
        self.setCheckable(True)
        self.setFixedSize(78, 78)
        self.setCursor(Qt.PointingHandCursor)
        self.setFlat(True)
        self.setStyleSheet("background: transparent; border: none;")

    def color(self) -> QColor:
        return self._color

    def set_color(self, color_hex: str) -> None:
        self._color = QColor(color_hex)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(78, 78)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(4, 4, -4, -4)
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), 14, 14)
        painter.setClipPath(path)
        painter.fillPath(path, QBrush(self._color))
        pen = QPen(QColor(255, 255, 255, 30))
        pen.setWidthF(1.1)
        painter.setPen(pen)
        painter.drawPath(path)
        if self.isChecked():
            ring_pen = QPen(QColor(255, 255, 255, 220))
            ring_pen.setWidthF(2.4)
            painter.setPen(ring_pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), 16, 16)


class AnimatedLabel(QLabel):
    """Label that fades when text changes."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._anim: Optional[QPropertyAnimation] = None

    def set_text_animated(self, text: str) -> None:
        if text == self.text():
            return
        self._anim = QPropertyAnimation(self._effect, b"opacity")
        self._anim.setDuration(180)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        def phase2() -> None:
            self.setText(text)
            self._anim = QPropertyAnimation(self._effect, b"opacity")
            self._anim.setDuration(260)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.OutCubic)
            self._anim.start()

        self._anim.finished.connect(phase2)
        self._anim.start()


class FadeStackedWidget(QWidget):
    """Stack of pages with a fade transition between them."""

    currentChanged = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._pages: List[QWidget] = []
        self._current: int = -1
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)

    def add_page(self, widget: QWidget) -> int:
        self._layout.addWidget(widget)
        widget.hide()
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(1.0)
        widget.setGraphicsEffect(effect)
        self._pages.append(widget)
        if self._current == -1:
            self._current = 0
            widget.show()
        return len(self._pages) - 1

    def set_current_index(self, index: int, animated: bool = True) -> None:
        if not 0 <= index < len(self._pages) or index == self._current:
            return
        old_widget = self._pages[self._current] if 0 <= self._current < len(self._pages) else None
        new_widget = self._pages[index]
        if not animated or old_widget is None:
            if old_widget is not None:
                old_widget.hide()
            new_widget.show()
            self._current = index
            self.currentChanged.emit(index)
            return

        old_effect = old_widget.graphicsEffect()
        new_effect = new_widget.graphicsEffect()
        if not isinstance(old_effect, QGraphicsOpacityEffect):
            old_effect = QGraphicsOpacityEffect(old_widget)
            old_widget.setGraphicsEffect(old_effect)
        if not isinstance(new_effect, QGraphicsOpacityEffect):
            new_effect = QGraphicsOpacityEffect(new_widget)
            new_widget.setGraphicsEffect(new_effect)

        new_effect.setOpacity(0.0)
        new_widget.show()

        group = QParallelAnimationGroup(self)
        fade_out = QPropertyAnimation(old_effect, b"opacity", self)
        fade_out.setDuration(180)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)
        fade_out.setEasingCurve(QEasingCurve.OutCubic)
        fade_in = QPropertyAnimation(new_effect, b"opacity", self)
        fade_in.setDuration(260)
        fade_in.setStartValue(0.0)
        fade_in.setEndValue(1.0)
        fade_in.setEasingCurve(QEasingCurve.OutCubic)
        group.addAnimation(fade_out)
        group.addAnimation(fade_in)

        def finalize() -> None:
            old_widget.hide()
            old_effect.setOpacity(1.0)
            self._current = index
            self.currentChanged.emit(index)

        group.finished.connect(finalize)
        group.start(QParallelAnimationGroup.DeleteWhenStopped)

    def current_index(self) -> int:
        return self._current
