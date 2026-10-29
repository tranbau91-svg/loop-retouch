"""Tab ④ “Chỉnh sửa / Retouch”: phiên chỉnh sửa non-destructive với thanh trượt tự dựng từ PARAMS của từng thao tác."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
                               QRadioButton, QScrollArea, QSlider, QToolBox, QVBoxLayout, QWidget)

from ..config import SUPPORTED_EXTS, is_supported
from ..edit import EditSession, OpContext, SessionCancelled, default_ops
from ..engine import unique_output_path
from ..image_io import load_image
from .widgets import CompareView, LatestOnlyRunner, run_task, to_qimage

log = logging.getLogger(__name__)
IMG_FILTER = "Ảnh (" + " ".join(f"*{e} *{e.upper()}" for e in sorted(SUPPORTED_EXTS)) + ")"
CHOICE_VI = {"all": "Tất cả", "largest": "Lớn nhất / người chính"}
SLIDER_SCALE = 100   # QSlider chỉ nhận số nguyên -> nhân tham số với hệ số này


class RetouchPanel(QWidget):
    def __init__(self, library, parent=None, ops_factory=default_ops):
        super().__init__(parent)
        self.library = library
        self.ops_factory = ops_factory
        self.ops = ops_factory()           # chỉ để dựng giao diện; mỗi phiên có bản riêng
        self.session: EditSession | None = None
        self.paths: list[str] = []
        self.runner = LatestOnlyRunner(self)
        self.busy = False
        self._loading = False
        self.widgets: dict[tuple[str, str], QWidget] = {}
        self._save_timer = QTimer(self, singleShot=True, interval=800)
        self._save_timer.timeout.connect(self._save_sidecar)
        self._build()
        self._set_enabled(False)

    # ================================================================ giao diện
    def _build(self):
        root = QHBoxLayout(self)
        left = QWidget()
        left.setMaximumWidth(400)
        lv = QVBoxLayout(left)
        b_open = QPushButton("Mở ảnh cần chỉnh…")
        b_open.clicked.connect(self.open_images)
        lv.addWidget(b_open)
        self.image_list = QListWidget()
        self.image_list.setMaximumHeight(110)
        self.image_list.currentItemChanged.connect(self._on_image_selected)
        lv.addWidget(self.image_list)

        self.toolbox = QToolBox()
        for op in self.ops:
            self.toolbox.addItem(self._build_op_page(op), op.label.replace("&", "&&"))
        lv.addWidget(self.toolbox, 1)

        row = QHBoxLayout()
        self.b_undo = QPushButton("↶ Hoàn tác")
        self.b_undo.clicked.connect(self.undo)
        self.b_redo = QPushButton("↷ Làm lại")
        self.b_redo.clicked.connect(self.redo)
        self.b_reset = QPushButton("Về ảnh gốc")
        self.b_reset.clicked.connect(self.reset)
        for b in (self.b_undo, self.b_redo, self.b_reset):
            row.addWidget(b)
        lv.addLayout(row)
        row = QHBoxLayout()
        self.b_export = QPushButton("Xuất ảnh này…")
        self.b_export.clicked.connect(self.export_current)
        self.b_export_all = QPushButton("Xuất cả bộ (cùng thiết lập)…")
        self.b_export_all.clicked.connect(self.export_all)
        row.addWidget(self.b_export)
        row.addWidget(self.b_export_all)
        lv.addLayout(row)
        self.strip_gps = QCheckBox("Xoá vị trí GPS khi xuất")
        lv.addWidget(self.strip_gps)
        root.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        mrow = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        for i, (mode, label) in enumerate((("split", "Chia đôi"), ("side", "Cạnh nhau"), ("before", "Trước"),
                                           ("after", "Sau"))):
            rb = QRadioButton(label)
            rb.setChecked(i == 0)
            rb.toggled.connect(lambda on, m=mode: on and self.compare.set_mode(m))
            self.mode_group.addButton(rb)
            mrow.addWidget(rb)
        mrow.addStretch(1)
        self.image_info = QLabel("")
        self.image_info.setStyleSheet("color:#8b949e")
        mrow.addWidget(self.image_info)
        self.status = QLabel("")
        mrow.addWidget(self.status)
        rv.addLayout(mrow)
        self.compare = CompareView()
        self.compare.stroke_finished.connect(self._add_stroke)
        rv.addWidget(self.compare, 1)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setMaximumHeight(150)
        self.info.setPlaceholderText("Các chỉnh sửa đang áp dụng và cảnh báo sẽ hiện ở đây.")
        rv.addWidget(self.info)
        root.addWidget(right, 1)

    def _build_op_page(self, op) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        v = QVBoxLayout(inner)
        sections: dict[str, QFormLayout] = {}
        for p in op.PARAMS:
            if p.kind == "hidden":
                continue
            sec = p.section or op.label
            if sec not in sections:
                gb = QGroupBox(sec.replace("&", "&&"))
                sections[sec] = QFormLayout(gb)
                v.addWidget(gb)
            form = sections[sec]
            if p.kind == "slider":
                w = QSlider(Qt.Horizontal)
                w.setRange(int(round(p.lo * SLIDER_SCALE)), int(round(p.hi * SLIDER_SCALE)))
                w.setSingleStep(max(1, int(p.step * SLIDER_SCALE)))
                w.setPageStep(max(1, int(p.step * SLIDER_SCALE * 10)))
                w.setValue(int(round(p.default * SLIDER_SCALE)))
                lbl = QLabel(f"{p.label}")
                val = QLabel(self._fmt(p.default))
                val.setMinimumWidth(42)
                w.valueChanged.connect(lambda iv, op=op, p=p, val=val: (val.setText(self._fmt(iv / SLIDER_SCALE)),
                                                                        self._changed(op, p, iv / SLIDER_SCALE)))
                if p.tip:
                    w.setToolTip(p.tip)
                h = QHBoxLayout()
                h.addWidget(w, 1)
                h.addWidget(val)
                form.addRow(lbl, h)
                w._value_label = val
            elif p.kind == "bool":
                w = QCheckBox(p.label.replace("&", "&&"))
                w.setChecked(bool(p.default))
                w.toggled.connect(lambda on, op=op, p=p: self._changed(op, p, on))
                form.addRow(w)
            elif p.kind == "choice":
                w = QComboBox()
                for c in p.choices:
                    w.addItem(CHOICE_VI.get(c, str(c)), c)
                w.currentIndexChanged.connect(lambda _i, op=op, p=p: self._changed(op, p, self.widgets[(op.key, p.name)].currentData()))
                form.addRow(p.label, w)
            elif p.kind == "file":
                w = QPushButton("Chọn file…")
                w.clicked.connect(lambda _=False, op=op, p=p: self._pick_file(op, p))
                clear = QPushButton("Bỏ")
                clear.clicked.connect(lambda _=False, op=op, p=p: self._changed(op, p, ""))
                h = QHBoxLayout()
                h.addWidget(w, 1)
                h.addWidget(clear)
                form.addRow(p.label, h)
            elif p.kind == "profile":
                w = QComboBox()
                w.currentIndexChanged.connect(lambda _i, op=op, p=p: self._changed(op, p, self.widgets[(op.key, p.name)].currentData() or ""))
                form.addRow(p.label, w)
            else:
                continue
            self.widgets[(op.key, p.name)] = w
        if op.key == "cleanup":
            v.addWidget(self._build_brush_controls())
        b = QPushButton(f"Đặt lại “{op.label}”")
        b.clicked.connect(lambda _=False, op=op: self._reset_op(op))
        v.addWidget(b)
        v.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return page

    def _build_brush_controls(self) -> QWidget:
        gb = QGroupBox("Cọ xoá")
        f = QFormLayout(gb)
        self.brush_on = QCheckBox("Bật cọ – tô lên ảnh bên phải để xoá")
        self.brush_on.toggled.connect(self._toggle_brush)
        f.addRow(self.brush_on)
        self.brush_size = QSlider(Qt.Horizontal)
        self.brush_size.setRange(1, 100)
        self.brush_size.setValue(15)
        self.brush_size.valueChanged.connect(self._brush_size_changed)
        f.addRow("Cỡ cọ", self.brush_size)
        row = QHBoxLayout()
        b1 = QPushButton("Bỏ nét cuối")
        b1.clicked.connect(self._undo_stroke)
        b2 = QPushButton("Xoá hết nét")
        b2.clicked.connect(self._clear_strokes)
        row.addWidget(b1)
        row.addWidget(b2)
        f.addRow(row)
        self._brush_size_changed(self.brush_size.value())
        return gb

    def _brush_size_changed(self, v):
        if hasattr(self, "compare"):
            self.compare.brush_radius = 0.002 + 0.058 * (v / 100.0) ** 1.5

    def _toggle_brush(self, on):
        self.compare.brush_enabled = on
        if on:
            self._brush_size_changed(self.brush_size.value())
        self._refresh_overlay()

    def _refresh_overlay(self):
        self.compare.overlay_strokes = list(self.session.params["cleanup"]["strokes"]) if self.session else []
        self.compare.update()

    def _add_stroke(self, pts, radius):
        if self.session is None or not pts:
            return
        strokes = list(self.session.params["cleanup"]["strokes"]) + [{"pts": pts, "r": radius}]
        self.session.set("cleanup", {"strokes": strokes}, label="Xoá vật thừa: nét cọ mới")
        self._after_param_change()

    def _undo_stroke(self):
        if self.session and self.session.params["cleanup"]["strokes"]:
            self.session.set("cleanup", {"strokes": self.session.params["cleanup"]["strokes"][:-1]},
                             label="Xoá vật thừa: bỏ nét cuối")
            self._after_param_change()

    def _clear_strokes(self):
        if self.session and self.session.params["cleanup"]["strokes"]:
            self.session.set("cleanup", {"strokes": []}, label="Xoá vật thừa: xoá hết nét")
            self._after_param_change()

    def _after_param_change(self):
        self.b_undo.setEnabled(self.session.history.can_undo())
        self.b_redo.setEnabled(self.session.history.can_redo())
        self._refresh_overlay()
        self._save_timer.start()
        self.request_preview()

    @staticmethod
    def _fmt(v: float) -> str:
        return f"{v:+.2f}" if abs(v) < 10 and v != int(v) else f"{v:+.0f}"

    def refresh_profiles(self):
        """Gọi khi danh sách hồ sơ phong cách thay đổi."""
        for (key, name), w in self.widgets.items():
            if isinstance(w, QComboBox) and any(p.kind == "profile" and p.name == name for o in self.ops
                                                if o.key == key for p in o.PARAMS):
                cur = w.currentData()
                w.blockSignals(True)
                w.clear()
                w.addItem("— Không dùng —", "")
                for s in self.library.list_profiles():
                    w.addItem(f"{s['name']} ({s['samples']} ảnh)", s["id"])
                idx = w.findData(cur)
                w.setCurrentIndex(max(0, idx))
                w.blockSignals(False)
        if self.session is not None:
            self.session.invalidate("style")
            self.request_preview()

    def _set_enabled(self, on: bool):
        for b in (self.b_undo, self.b_redo, self.b_reset, self.b_export, self.b_export_all, self.toolbox):
            b.setEnabled(on)

    # ================================================================ đồng bộ control <-> phiên
    def _load_controls(self):
        if self.session is None:
            return
        self._loading = True
        try:
            for op in self.session.ops:
                vals = self.session.params[op.key]
                for p in op.PARAMS:
                    w = self.widgets.get((op.key, p.name))
                    if w is None:
                        continue
                    v = vals[p.name]
                    if isinstance(w, QSlider):
                        w.setValue(int(round(float(v) * SLIDER_SCALE)))
                        w._value_label.setText(self._fmt(float(v)))
                    elif isinstance(w, QCheckBox):
                        w.setChecked(bool(v))
                    elif isinstance(w, QComboBox):
                        idx = w.findData(v)
                        w.setCurrentIndex(max(0, idx))
                    elif isinstance(w, QPushButton) and p.kind == "file":
                        w.setText(Path(v).name if v else "Chọn file…")
        finally:
            self._loading = False
        self.b_undo.setEnabled(self.session.history.can_undo())
        self.b_redo.setEnabled(self.session.history.can_redo())
        self._refresh_overlay()

    def _changed(self, op, p, value):
        if self._loading or self.session is None:
            return
        self.session.set(op.key, {p.name: value}, label=f"{op.label}: {p.label}")
        if p.kind == "file":
            w = self.widgets[(op.key, p.name)]
            w.setText(Path(value).name if value else "Chọn file…")
        self.b_undo.setEnabled(True)
        self.b_redo.setEnabled(False)
        self._save_timer.start()
        self.request_preview()

    def _pick_file(self, op, p):
        f, _ = QFileDialog.getOpenFileName(self, p.label, "", "LUT 3D (*.cube *.CUBE)")
        if f:
            self._changed(op, p, f)

    def _reset_op(self, op):
        if self.session is None:
            return
        self.session.set(op.key, op.defaults(), label=f"Đặt lại {op.label}")
        self._load_controls()
        self._save_timer.start()
        self.request_preview()

    def undo(self):
        if self.session and self.session.undo():
            self._load_controls()
            self._save_timer.start()
            self.request_preview()

    def redo(self):
        if self.session and self.session.redo():
            self._load_controls()
            self._save_timer.start()
            self.request_preview()

    def reset(self):
        if self.session:
            self.session.reset()
            self._load_controls()
            self._save_timer.start()
            self.request_preview()

    def _save_sidecar(self):
        if self.session is not None:
            try:
                self.session.save_sidecar()
            except OSError as e:
                log.warning("Không lưu được phiên chỉnh: %s", e)

    # ================================================================ ảnh
    def open_images(self, files: list[str] | None = None):
        if files is None or isinstance(files, bool):
            files, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh cần chỉnh", "", IMG_FILTER)
        files = [f for f in files if is_supported(f)]
        if not files:
            return
        self.paths = files
        self.image_list.clear()
        for f in files:
            it = QListWidgetItem(Path(f).name)
            it.setData(Qt.UserRole, f)
            it.setToolTip(f)
            self.image_list.addItem(it)
        self.image_list.setCurrentRow(0)

    def _on_image_selected(self, cur, _prev):
        if cur is None:
            return
        path = cur.data(Qt.UserRole)
        if self.session is not None:
            self._save_sidecar()
            self.session.close()
            self.session = None
        self._set_enabled(False)
        self.compare.set_images(None, None)
        self.status.setText(f"Đang đọc {Path(path).name}…")
        ops_factory, lib = self.ops_factory, self.library

        def load():
            li = load_image(path)
            saved = EditSession.load_sidecar_params(path)
            return EditSession(li, ops_factory(), OpContext(library=lib), params=saved), saved is not None

        def done(res):
            self.session, restored = res
            self._set_enabled(True)
            self._load_controls()
            li = self.session.source
            self.image_info.setText(f"{Path(path).name} · {li.size[0]}×{li.size[1]} · {li.bit_depth}-bit"
                                    + (" · đã khôi phục phiên chỉnh trước" if restored else ""))
            self.compare.set_images(to_qimage(self.session.proxy), None)
            self.request_preview()

        run_task(load, done, self._error)

    def request_preview(self):
        s = self.session
        if s is None:
            return
        self.status.setText("Đang xử lý…")

        def job(cancel):
            img = s.render_preview(cancel)
            return s, img, s.describe()

        def done(res):
            sess, img, lines = res
            if sess is not self.session:
                return
            self.compare.set_images(to_qimage(sess.proxy), to_qimage(img))
            self.info.setPlainText("\n".join(lines) if lines else "Chưa có chỉnh sửa nào (đang hiển thị ảnh gốc).")
            self.status.setText("Xem trước" + (" · có cảnh báo" if sess.errors else ""))

        def err(msg):
            if "SessionCancelled" not in msg:
                self._error(msg)

        self.runner.submit(job, done, err)

    def _error(self, msg: str):
        self.status.setText(f"Lỗi: {msg}")
        QMessageBox.warning(self, "Retouch", msg)

    # ================================================================ xuất
    def export_current(self):
        s = self.session
        if s is None:
            return
        src = Path(s.source.path)
        ext = ".tif" if s.source.bit_depth == 16 else ".jpg"
        default = unique_output_path(src.parent / "Loop Retouch Export", src, "retouch", ext)
        out, _ = QFileDialog.getSaveFileName(self, "Xuất ảnh", str(default), "JPEG (*.jpg);;TIFF (*.tif);;PNG (*.png)")
        if not out:
            return
        self._save_sidecar()
        self.status.setText("Đang xuất độ phân giải gốc…")
        self._set_enabled(False)
        gps = self.strip_gps.isChecked()
        run_task(lambda: s.export(out, overwrite=Path(out).exists(), strip_gps=gps),
                 lambda p: (self._set_enabled(True), self.status.setText(f"Đã xuất: {p}")),
                 lambda e: (self._set_enabled(True), self._error(e)))

    def export_all(self):
        s = self.session
        if s is None or not self.paths:
            return
        d = QFileDialog.getExistingDirectory(self, "Thư mục xuất (không ghi đè ảnh gốc)")
        if not d:
            return
        params = {k: dict(v) for k, v in s.params.items()}
        paths, ops_factory, lib, gps = list(self.paths), self.ops_factory, self.library, self.strip_gps.isChecked()
        self._set_enabled(False)

        def job(prog):
            res = {"ok": [], "errors": [], "warnings": []}
            for i, path in enumerate(paths):
                prog(i, len(paths), Path(path).name)
                try:
                    li = load_image(path)
                    sess = EditSession(li, ops_factory(), OpContext(library=lib), params=params)
                    ext = ".tif" if li.bit_depth == 16 else ".jpg"
                    out = sess.export(unique_output_path(d, path, "retouch", ext), strip_gps=gps)
                    if sess.errors:
                        res["warnings"].append(f"{Path(path).name}: " + "; ".join(sess.errors.values()))
                    sess.close()
                    res["ok"].append(str(out))
                except SessionCancelled:
                    break
                except Exception as e:
                    res["errors"].append(f"{Path(path).name}: {e}")
            prog(len(paths), len(paths), "")
            return res

        def done(res):
            self._set_enabled(True)
            msg = f"Đã xuất {len(res['ok'])}/{len(paths)} ảnh vào:\n{d}"
            for title, key in (("Cảnh báo", "warnings"), ("Lỗi", "errors")):
                if res[key]:
                    msg += f"\n\n{title}:\n" + "\n".join(res[key][:10])
            self.status.setText(f"Đã xuất {len(res['ok'])} ảnh")
            QMessageBox.information(self, "Xuất cả bộ", msg)

        run_task(job, done, lambda e: (self._set_enabled(True), self._error(e)),
                 lambda a, b, n: self.status.setText(f"Đang xuất {a}/{b} {n}"))
