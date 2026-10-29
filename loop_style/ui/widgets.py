"""Widget dùng chung: chạy tác vụ nền, chuyển numpy -> QImage, khung so sánh Before/After."""
from __future__ import annotations

import logging
import traceback

import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

log = logging.getLogger(__name__)


class _Signals(QObject):
    done = Signal(object)
    error = Signal(str)
    progress = Signal(int, int, str)


class Task(QRunnable):
    """Chạy fn(progress_cb) ở luồng nền; kết quả/lỗi/tiến trình trả về luồng giao diện qua signal."""

    def __init__(self, fn, with_progress: bool = False):
        super().__init__()
        self.fn = fn
        self.with_progress = with_progress
        self.signals = _Signals()
        self.setAutoDelete(True)

    def run(self):
        try:
            res = self.fn(self.signals.progress.emit) if self.with_progress else self.fn()
            self.signals.done.emit(res)
        except Exception as e:  # mọi lỗi phải hiện cho người dùng, không làm treo giao diện
            if type(e).__name__ == "SessionCancelled":      # bị thay bằng yêu cầu mới hơn – không phải lỗi
                self.signals.error.emit("SessionCancelled")
                return
            log.error("Tác vụ lỗi: %s\n%s", e, traceback.format_exc())
            self.signals.error.emit(str(e) or type(e).__name__)


_alive: set = set()   # giữ tham chiếu tới signals cho tới khi tác vụ xong (tránh bị thu gom rác -> mất kết quả)


def run_task(fn, on_done=None, on_error=None, on_progress=None) -> Task:
    t = Task(fn, with_progress=on_progress is not None)
    sig = t.signals
    t.setAutoDelete(False)
    _alive.add(t)
    sig.done.connect(lambda _r: _alive.discard(t))
    sig.error.connect(lambda _e: _alive.discard(t))
    if on_done:
        t.signals.done.connect(on_done)
    if on_error:
        t.signals.error.connect(on_error)
    if on_progress:
        t.signals.progress.connect(on_progress)
    QThreadPool.globalInstance().start(t)
    return t


class LatestOnlyRunner(QObject):
    """Chỉ một tác vụ chạy tại một thời điểm; yêu cầu mới thay thế yêu cầu đang chờ (kéo thanh trượt liên tục
    không làm chồng nhiều lần render). Tác vụ nhận hàm cancel() để dừng sớm khi đã có yêu cầu mới hơn."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._pending = None
        self._generation = 0

    @property
    def busy(self) -> bool:
        return self._running or self._pending is not None

    def submit(self, fn, on_done=None, on_error=None):
        self._generation += 1
        self._pending = (fn, on_done, on_error, self._generation)
        if not self._running:
            self._start_next()

    def _start_next(self):
        if self._pending is None:
            return
        fn, on_done, on_error, gen = self._pending
        self._pending = None
        self._running = True
        cancel = lambda: self._pending is not None  # noqa: E731

        def finish(cb, value):
            self._running = False
            if cb is not None and gen == self._generation:
                cb(value)
            self._start_next()

        run_task(lambda: fn(cancel), lambda r: finish(on_done, r), lambda e: finish(on_error, e))


def to_qimage(rgb: np.ndarray) -> QImage:
    u8 = np.ascontiguousarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8))
    h, w = u8.shape[:2]
    return QImage(u8.data, w, h, 3 * w, QImage.Format_RGB888).copy()


class CompareView(QWidget):
    """Hiển thị Trước/Sau: chế độ chia đôi (kéo thanh giữa), chỉ Trước, chỉ Sau, hoặc đặt cạnh nhau.
    Chế độ cọ: tô lên ảnh, phát stroke_finished(điểm chuẩn hoá [[x, y]…], bán kính theo bề rộng ảnh)."""
    MODES = ("split", "before", "after", "side")
    stroke_finished = Signal(list, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.brush_enabled = False
        self.brush_radius = 0.01
        self.overlay_strokes: list = []
        self._stroke: list = []
        self.before: QImage | None = None
        self.after: QImage | None = None
        self.mode = "split"
        self.split = 0.5
        self.setMinimumSize(400, 300)
        self.setMouseTracking(True)
        self._drag = False
        self.placeholder = "Mở ảnh cần chỉnh để xem trước / sau"

    def set_images(self, before: QImage | None, after: QImage | None):
        self.before, self.after = before, after
        self.update()

    def set_mode(self, mode: str):
        self.mode = mode
        self.update()

    def _fit(self, img: QImage, area: QRectF) -> QRectF:
        s = min(area.width() / img.width(), area.height() / img.height())
        w, h = img.width() * s, img.height() * s
        return QRectF(area.x() + (area.width() - w) / 2, area.y() + (area.height() - h) / 2, w, h)

    def _image_rect(self) -> QRectF | None:
        """Khung ảnh “sau” đang hiển thị (nơi tô cọ)."""
        if self.before is None:
            return None
        area = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if self.mode == "side":
            half = QRectF(area.x(), area.y(), area.width() / 2 - 4, area.height())
            return self._fit(self.after or self.before, half.translated(area.width() / 2 + 4, 0))
        return self._fit(self.before, area)

    def _draw_strokes(self, p: QPainter):
        r = self._image_rect()
        if r is None or not self.brush_enabled:
            return
        for st in self.overlay_strokes + ([{"pts": self._stroke, "r": self.brush_radius}] if self._stroke else []):
            pen = QPen(QColor(255, 60, 60, 120), max(1.0, 2 * st["r"] * r.width()))
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            pts = [QPointF(r.x() + x * r.width(), r.y() + y * r.height()) for x, y in st["pts"]]
            if len(pts) == 1:
                p.drawPoint(pts[0])
            for a, b in zip(pts, pts[1:]):
                p.drawLine(a, b)

    def paintEvent(self, _):
        p = QPainter(self)
        self._paint(p)
        self._draw_strokes(p)

    def _paint(self, p: QPainter):
        p.fillRect(self.rect(), QColor("#0d1117"))
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if self.before is None:
            p.setPen(QColor("#6e7681"))
            p.drawText(self.rect(), Qt.AlignCenter, self.placeholder)
            return
        after = self.after or self.before
        area = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if self.mode == "side":
            half = QRectF(area.x(), area.y(), area.width() / 2 - 4, area.height())
            r1 = self._fit(self.before, half)
            r2 = self._fit(after, half.translated(area.width() / 2 + 4, 0))
            p.drawImage(r1, self.before)
            p.drawImage(r2, after)
            self._label(p, r1, "TRƯỚC")
            self._label(p, r2, "SAU")
            return
        r = self._fit(self.before, area)
        if self.mode == "before":
            p.drawImage(r, self.before)
            self._label(p, r, "TRƯỚC")
            return
        if self.mode == "after":
            p.drawImage(r, after)
            self._label(p, r, "SAU")
            return
        x = r.x() + r.width() * self.split
        p.drawImage(r, after)
        src_w = self.before.width() * self.split
        p.drawImage(QRectF(r.x(), r.y(), x - r.x(), r.height()), self.before,
                    QRectF(0, 0, src_w, self.before.height()))
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawLine(QPointF(x, r.y()), QPointF(x, r.bottom()))
        self._label(p, QRectF(r.x(), r.y(), x - r.x(), 30), "TRƯỚC")
        self._label(p, QRectF(x, r.y(), r.right() - x, 30), "SAU", right=True)

    def _label(self, p: QPainter, r: QRectF, text: str, right: bool = False):
        p.setPen(QColor("#ffffff"))
        p.fillRect(QRectF(r.right() - 64 if right else r.x() + 6, r.y() + 6, 58, 20), QColor(0, 0, 0, 140))
        p.drawText(QRectF(r.right() - 64 if right else r.x() + 6, r.y() + 6, 58, 20), Qt.AlignCenter, text)

    def _set_split(self, x: float):
        if self.before is None:
            return
        r = self._fit(self.before, QRectF(self.rect()).adjusted(8, 8, -8, -8))
        self.split = float(np.clip((x - r.x()) / max(r.width(), 1), 0, 1))
        self.update()

    def _norm(self, pos):
        r = self._image_rect()
        if r is None or r.width() < 1:
            return None
        x, y = (pos.x() - r.x()) / r.width(), (pos.y() - r.y()) / r.height()
        return [float(np.clip(x, 0, 1)), float(np.clip(y, 0, 1))] if -0.02 <= x <= 1.02 and -0.02 <= y <= 1.02 else None

    def mousePressEvent(self, e):
        if self.brush_enabled:
            pt = self._norm(e.position())
            self._stroke = [pt] if pt else []
            self.update()
            return
        if self.mode == "split":
            self._drag = True
            self._set_split(e.position().x())

    def mouseMoveEvent(self, e):
        if self.brush_enabled and self._stroke:
            pt = self._norm(e.position())
            if pt:
                self._stroke.append(pt)
                self.update()
            return
        if self._drag:
            self._set_split(e.position().x())

    def mouseReleaseEvent(self, _):
        self._drag = False
        if self.brush_enabled and self._stroke:
            pts, self._stroke = self._stroke, []
            self.stroke_finished.emit(pts, float(self.brush_radius))
            self.update()
