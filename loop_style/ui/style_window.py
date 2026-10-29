"""Cửa sổ "AI Style Learning": quản lý hồ sơ phong cách, ảnh mẫu, đặc trưng, áp dụng và so sánh Before/After."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QRadioButton, QSlider, QSplitter, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from ..config import APP_NAME, SUPPORTED_EXTS, is_supported
from ..describe import feature_rows, plan_lines
from ..engine import StyleTransferEngine, unique_output_path
from ..image_io import load_image, resize_max, save_image
from ..library import StyleLibrary
from ..profile import GROUPS, StyleProfile, merge_settings
from .retouch_panel import RetouchPanel
from .widgets import CompareView, run_task, to_qimage

log = logging.getLogger(__name__)
PREVIEW_SIDE = 1800
IMG_FILTER = "Ảnh (" + " ".join(f"*{e} *{e.upper()}" for e in sorted(SUPPORTED_EXTS)) + ")"
STATUS_VI = {"empty": "Trống", "needs_analysis": "Cần phân tích", "ready": "Đã phân tích", "error": "Lỗi",
             "analyzing": "Đang phân tích"}
SAMPLE_VI = {"pending": "chưa phân tích", "ok": "đã phân tích", "error": "lỗi", "missing": "mất file"}


class StyleLearningWindow(QMainWindow):
    def __init__(self, library: StyleLibrary | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} – Học phong cách")
        self.resize(1440, 900)
        self.lib = library or StyleLibrary()
        self.engine = StyleTransferEngine()
        self.profile: StyleProfile | None = None
        self.busy = False
        # trạng thái phần Áp dụng
        self.work: dict | None = None        # {"path", "li", "preview", "prep", "plan", "plan_key"}
        self.history: list[dict] = []
        self.redo_stack: list[dict] = []
        self._render_token = 0
        self.batch_paths: list[str] = []

        self._build()
        self.reload_profiles()
        self._debounce = QTimer(self, singleShot=True, interval=160)
        self._debounce.timeout.connect(self._rerender)

    # ================================================================ dựng giao diện
    def _build(self):
        split = QSplitter(Qt.Horizontal)
        self.setCentralWidget(split)

        # ---- cột trái: danh sách hồ sơ
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.addWidget(QLabel("<b>Hồ sơ phong cách</b>"))
        self.profile_list = QListWidget()
        self.profile_list.currentItemChanged.connect(self._on_profile_selected)
        lv.addWidget(self.profile_list, 1)
        row = QHBoxLayout()
        b_new = QPushButton("＋ Tạo hồ sơ mới")
        b_new.clicked.connect(self.create_profile)
        row.addWidget(b_new)
        b_more = QPushButton("⋯")
        b_more.setFixedWidth(36)
        menu = QMenu(self)
        for text, fn in (("Đổi tên", self.rename_profile), ("Xoá hồ sơ", self.delete_profile), (None, None),
                         ("Sao lưu hồ sơ đang chọn…", self.backup_current), ("Sao lưu tất cả…", self.backup_all),
                         ("Khôi phục từ file sao lưu…", self.restore_backup)):
            if text is None:
                menu.addSeparator()
            else:
                a = QAction(text, self)
                a.triggered.connect(fn)
                menu.addAction(a)
        b_more.setMenu(menu)
        row.addWidget(b_more)
        lv.addLayout(row)
        split.addWidget(left)

        # ---- bên phải: các tab
        right = QWidget()
        rv = QVBoxLayout(right)
        self.header = QLabel("Chọn hoặc tạo một hồ sơ phong cách")
        self.header.setWordWrap(True)
        self.header.setStyleSheet("font-size:15px;padding:4px")
        rv.addWidget(self.header)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_samples_tab(), "① Ảnh mẫu")
        self.tabs.addTab(self._build_features_tab(), "② Đặc trưng đã học")
        self.tabs.addTab(self._build_apply_tab(), "③ Áp dụng phong cách")
        self.retouch = RetouchPanel(self.lib)
        self.tabs.addTab(self.retouch, "④ Chỉnh sửa / Retouch")
        rv.addWidget(self.tabs, 1)
        st = QHBoxLayout()
        self.status_lbl = QLabel("")
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(320)
        self.progress.setVisible(False)
        st.addWidget(self.status_lbl, 1)
        st.addWidget(self.progress)
        rv.addLayout(st)
        split.addWidget(right)
        split.setSizes([260, 1180])

    def _build_samples_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        row = QHBoxLayout()
        self.b_add = QPushButton("＋ Thêm ảnh mẫu…")
        self.b_add.clicked.connect(self.add_samples)
        self.b_add_dir = QPushButton("＋ Thêm thư mục…")
        self.b_add_dir.clicked.connect(self.add_folder)
        self.b_excl = QPushButton("Loại khỏi phân tích")
        self.b_excl.clicked.connect(lambda: self.set_excluded(True))
        self.b_incl = QPushButton("Dùng lại")
        self.b_incl.clicked.connect(lambda: self.set_excluded(False))
        self.b_rm = QPushButton("Xoá khỏi hồ sơ")
        self.b_rm.clicked.connect(self.remove_samples)
        self.b_relink = QPushButton("Tìm ảnh bị di chuyển…")
        self.b_relink.clicked.connect(self.relink)
        for b in (self.b_add, self.b_add_dir, self.b_excl, self.b_incl, self.b_rm, self.b_relink):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        self.sample_grid = QListWidget()
        self.sample_grid.setViewMode(QListWidget.IconMode)
        self.sample_grid.setIconSize(QSize(180, 180))
        self.sample_grid.setGridSize(QSize(200, 236))
        self.sample_grid.setResizeMode(QListWidget.Adjust)
        self.sample_grid.setMovement(QListWidget.Static)
        self.sample_grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.sample_grid.setWordWrap(True)
        self.sample_grid.setAcceptDrops(False)
        v.addWidget(self.sample_grid, 1)
        row2 = QHBoxLayout()
        self.sample_info = QLabel("")
        row2.addWidget(self.sample_info, 1)
        self.b_analyze = QPushButton("Phân tích và cập nhật phong cách")
        self.b_analyze.setStyleSheet("QPushButton{background:#1f6feb;color:white;padding:8px 16px;font-weight:bold}")
        self.b_analyze.clicked.connect(lambda: self.analyze(False))
        self.b_reanalyze = QPushButton("Phân tích lại toàn bộ")
        self.b_reanalyze.clicked.connect(lambda: self.analyze(True))
        row2.addWidget(self.b_reanalyze)
        row2.addWidget(self.b_analyze)
        v.addLayout(row2)
        return w

    def _build_features_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.conf_lbl = QLabel("")
        self.conf_lbl.setWordWrap(True)
        v.addWidget(self.conf_lbl)
        self.swatches = QLabel("")
        v.addWidget(self.swatches)
        self.feat_tree = QTreeWidget()
        self.feat_tree.setHeaderLabels(["Đặc trưng", "Trung vị", "Khoảng p25–p75", "Số ảnh"])
        self.feat_tree.setColumnWidth(0, 420)
        self.feat_tree.setColumnWidth(1, 120)
        self.feat_tree.setColumnWidth(2, 180)
        v.addWidget(self.feat_tree, 1)
        note = QLabel("ⓘ Đây là đặc trưng đo trực tiếp từ pixel ảnh mẫu và được tổng hợp bằng trung vị/percentile. "
                      "Hệ thống KHÔNG huấn luyện mô hình học sâu; thành phần AI duy nhất là bộ phát hiện khuôn mặt "
                      "(YuNet) dùng để định vị vùng da.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#8b949e")
        v.addWidget(note)
        return w

    def _build_apply_tab(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        # --- cột điều khiển
        ctrl = QWidget()
        ctrl.setMaximumWidth(380)
        cv = QVBoxLayout(ctrl)
        b_open = QPushButton("Mở ảnh cần chỉnh…")
        b_open.clicked.connect(self.open_targets)
        cv.addWidget(b_open)
        self.target_list = QListWidget()
        self.target_list.setMaximumHeight(130)
        self.target_list.currentItemChanged.connect(self._on_target_selected)
        cv.addWidget(self.target_list)

        f = QFormLayout()
        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self._on_combo_profile)
        f.addRow("Hồ sơ:", self.profile_combo)
        srow = QHBoxLayout()
        self.strength = QSlider(Qt.Horizontal)
        self.strength.setRange(0, 100)
        self.strength.setValue(80)
        self.strength_lbl = QLabel("80%")
        self.strength.valueChanged.connect(lambda v: (self.strength_lbl.setText(f"{v}%"), self._debounce.start()))
        self.strength.sliderReleased.connect(self._commit_state)
        srow.addWidget(self.strength, 1)
        srow.addWidget(self.strength_lbl)
        f.addRow("Cường độ:", srow)
        cv.addLayout(f)

        gb = QGroupBox("Nhóm điều chỉnh")
        gl = QVBoxLayout(gb)
        self.group_checks: dict[str, QCheckBox] = {}
        for k, label in GROUPS.items():
            c = QCheckBox(label.replace("&", "&&"))
            c.setChecked(True)
            c.toggled.connect(lambda _=None: (self._commit_state(), self._debounce.start()))
            gl.addWidget(c)
            self.group_checks[k] = c
        cv.addWidget(gb)

        ob = QGroupBox("Tinh chỉnh thêm (áp lên phong cách)")
        of = QFormLayout(ob)
        self.offsets: dict[str, QSlider] = {}
        for k, label in (("exposure", "Sáng"), ("warmth", "Ấm / lạnh"), ("tint", "Hồng / xanh"), ("saturation", "Bão hoà")):
            s = QSlider(Qt.Horizontal)
            s.setRange(-100, 100)
            s.setValue(0)
            s.sliderReleased.connect(self._on_offsets_changed)
            s.setToolTip("Kéo rồi thả để cập nhật. Nhấp đúp nhãn để đặt lại.")
            of.addRow(label, s)
            self.offsets[k] = s
        cv.addWidget(ob)

        self.b_apply = QPushButton("Áp dụng phong cách")
        self.b_apply.setStyleSheet("QPushButton{background:#1f6feb;color:white;padding:8px;font-weight:bold}")
        self.b_apply.clicked.connect(self.apply_style)
        cv.addWidget(self.b_apply)
        row = QHBoxLayout()
        self.b_undo = QPushButton("↶ Hoàn tác")
        self.b_undo.clicked.connect(self.undo)
        self.b_redo = QPushButton("↷ Làm lại")
        self.b_redo.clicked.connect(self.redo)
        self.b_reset = QPushButton("Về ảnh gốc")
        self.b_reset.clicked.connect(self.reset_original)
        for b in (self.b_undo, self.b_redo, self.b_reset):
            row.addWidget(b)
        cv.addLayout(row)
        row = QHBoxLayout()
        self.b_export = QPushButton("Xuất ảnh này…")
        self.b_export.clicked.connect(self.export_current)
        self.b_export_all = QPushButton("Xuất cả bộ…")
        self.b_export_all.clicked.connect(self.export_batch)
        row.addWidget(self.b_export)
        row.addWidget(self.b_export_all)
        cv.addLayout(row)
        b_save = QPushButton("Lưu thiết lập này vào hồ sơ")
        b_save.setToolTip("Ghi cường độ, nhóm điều chỉnh và tinh chỉnh hiện tại thành thiết lập đã xác nhận của hồ sơ")
        b_save.clicked.connect(self.save_settings)
        cv.addWidget(b_save)
        cv.addStretch(1)
        h.addWidget(ctrl)

        # --- khung xem
        view = QWidget()
        vv = QVBoxLayout(view)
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
        vv.addLayout(mrow)
        self.compare = CompareView()
        vv.addWidget(self.compare, 1)
        self.plan_text = QPlainTextEdit()
        self.plan_text.setReadOnly(True)
        self.plan_text.setMaximumHeight(170)
        self.plan_text.setPlaceholderText("Các thông số engine thực sự áp dụng cho ảnh này sẽ hiện ở đây.")
        vv.addWidget(self.plan_text)
        h.addWidget(view, 1)
        return w

    # ================================================================ tiện ích
    def _set_busy(self, busy: bool, text: str = ""):
        self.busy = busy
        self.progress.setVisible(busy)
        self.progress.setRange(0, 0)
        self.status_lbl.setText(text)
        for b in (self.b_add, self.b_add_dir, self.b_analyze, self.b_reanalyze, self.b_rm, self.b_excl, self.b_incl,
                  self.b_relink, self.b_apply, self.b_export, self.b_export_all):
            b.setEnabled(not busy)

    def _progress(self, done: int, total: int, name: str):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)
        self.status_lbl.setText(f"{done}/{total} {name}")

    def _error(self, msg: str, title: str = "Lỗi"):
        self._set_busy(False, f"Lỗi: {msg}")
        QMessageBox.warning(self, title, msg)

    # ================================================================ hồ sơ
    def reload_profiles(self, select_id: str | None = None):
        select_id = select_id or (self.profile.id if self.profile else None)
        self.profile_list.blockSignals(True)
        self.profile_combo.blockSignals(True)
        self.profile_list.clear()
        self.profile_combo.clear()
        sel_row = 0
        for i, s in enumerate(self.lib.list_profiles()):
            conf = f" · tin cậy {s['confidence']}" if s.get("confidence") else ""
            it = QListWidgetItem(f"{s['name']}\n{s['samples']} ảnh · {STATUS_VI.get(s['status'], s['status'])}{conf}")
            it.setData(Qt.UserRole, s["id"])
            self.profile_list.addItem(it)
            self.profile_combo.addItem(s["name"], s["id"])
            if s["id"] == select_id:
                sel_row = i
        self.profile_list.blockSignals(False)
        self.profile_combo.blockSignals(False)
        if hasattr(self, "retouch"):
            self.retouch.refresh_profiles()
        if self.profile_list.count():
            self.profile_list.setCurrentRow(sel_row)
            self._on_profile_selected(self.profile_list.currentItem(), None)
        else:
            self.profile = None
            self._refresh_profile_view()

    def _on_profile_selected(self, cur, _prev):
        if cur is None:
            return
        try:
            self.profile = self.lib.get(cur.data(Qt.UserRole))
        except Exception as e:
            self._error(str(e))
            return
        if self.lib.refresh_missing(self.profile):
            self.lib.store.save(self.profile)
        idx = self.profile_combo.findData(self.profile.id)
        if idx >= 0 and idx != self.profile_combo.currentIndex():
            self.profile_combo.setCurrentIndex(idx)
        self._refresh_profile_view()

    def _refresh_profile_view(self):
        p = self.profile
        self.sample_grid.clear()
        self.feat_tree.clear()
        if p is None:
            self.header.setText("Chưa có hồ sơ nào. Bấm “＋ Tạo hồ sơ mới”, ví dụ: Loop Wedding Natural.")
            self.sample_info.setText("")
            self.conf_lbl.setText("")
            self.swatches.setText("")
            return
        n_ok = len(p.usable_samples())
        n_ex = sum(s.excluded for s in p.samples)
        n_miss = sum(s.status == "missing" for s in p.samples)
        conf = p.confidence.get("level") if p.confidence else None
        self.header.setText(f"<b>{p.name}</b> — {len(p.samples)} ảnh mẫu ({n_ok} đang dùng, {n_ex} bị loại, "
                            f"{n_miss} mất file) · Trạng thái: {STATUS_VI.get(p.status, p.status)}"
                            + (f" · Độ tin cậy: <b>{conf}</b>" if conf else "")
                            + f" · Cập nhật: {p.updated_at.replace('T', ' ')}")
        outliers = (p.confidence or {}).get("outliers", {})
        for s in p.samples:
            icon = QIcon(QPixmap(s.thumb)) if s.thumb and Path(s.thumb).is_file() else QIcon()
            tag = SAMPLE_VI.get(s.status, s.status)
            if s.excluded:
                tag = "đã loại"
            elif s.id in outliers:
                tag += " · lệch nhiều"
            it = QListWidgetItem(icon, f"{Path(s.path).name}\n[{tag}]")
            it.setData(Qt.UserRole, s.id)
            tip = [s.path, f"Thêm: {s.added_at}", f"Phân tích: {s.analyzed_at or '–'}"]
            if s.error:
                tip.append(f"Lỗi: {s.error}")
            if s.features:
                tip.append("Điều kiện: " + ", ".join(s.features["conditions"].get("labels", [])))
                if s.id in outliers:
                    tip.append("Lệch ở: " + ", ".join(outliers[s.id]))
            it.setToolTip("\n".join(tip))
            if s.excluded or s.status in ("missing", "error"):
                it.setForeground(QColor("#6e7681"))
            if s.status == "error":
                it.setForeground(QColor("#f85149"))
            self.sample_grid.addItem(it)
        self.sample_info.setText("Gợi ý: 10–30 ảnh đã chỉnh hoàn chỉnh, cùng một phong cách, nhiều cảnh khác nhau."
                                 if len(p.samples) < 10 else "")
        # --- tab đặc trưng
        c = p.confidence or {}
        lines = []
        if c:
            lines.append(f"<b>Độ tin cậy: {c.get('level')}</b> (điểm {c.get('score')}) – " + "; ".join(c.get("reasons", [])))
            if c.get("condition_groups"):
                lines.append(f"Nhóm điều kiện ánh sáng: {c['condition_groups']} · Ảnh mẫu phát hiện được mặt: "
                             f"{c.get('skin_samples', 0)}")
        lines += [f"<span style='color:#d29922'>⚠ {w}</span>" for w in p.warnings]
        self.conf_lbl.setText("<br>".join(lines) or "Chưa phân tích.")
        dom = []
        for s in p.usable_samples()[:12]:
            for d in s.features["color"]["dominant"][:3]:
                dom.append(d["hex"])
        self.swatches.setText("Màu chủ đạo trong ảnh mẫu: " + "".join(
            f"<span style='background:{h};color:{h}'>████</span>" for h in dom[:24]) if dom else "")
        groups: dict[str, QTreeWidgetItem] = {}
        for grp, label, med, rng, n in feature_rows(p):
            if grp not in groups:
                groups[grp] = QTreeWidgetItem(self.feat_tree, [grp])
                groups[grp].setExpanded(True)
            QTreeWidgetItem(groups[grp], [label, med, rng, n])
        if p.recommended:
            r = QTreeWidgetItem(self.feat_tree, ["Thông số mục tiêu (editable parameters)"])
            for k, v in p.recommended.items():
                QTreeWidgetItem(r, [k, _short(v), "", ""])
        st = QTreeWidgetItem(self.feat_tree, ["Thiết lập người dùng đã xác nhận" if p.settings.get("confirmed")
                                              else "Thiết lập người dùng (chưa xác nhận)"])
        for k, v in p.settings.items():
            QTreeWidgetItem(st, [k, _short(v), "", ""])
        QTreeWidgetItem(self.feat_tree, ["Mô hình học sâu đã huấn luyện", "Không có", "", ""])
        # đồng bộ thiết lập vào tab Áp dụng nếu chưa có ảnh đang làm
        if self.work is None:
            self._load_settings_to_controls(p.settings)

    def create_profile(self):
        name, ok = QInputDialog.getText(self, "Tạo hồ sơ phong cách", "Tên hồ sơ (ví dụ: Loop Wedding Natural):")
        if not ok or not name.strip():
            return
        try:
            p = self.lib.create_profile(name)
        except Exception as e:
            self._error(str(e))
            return
        self.reload_profiles(p.id)
        self.tabs.setCurrentIndex(0)

    def rename_profile(self):
        if not self.profile:
            return
        name, ok = QInputDialog.getText(self, "Đổi tên", "Tên mới:", text=self.profile.name)
        if ok and name.strip():
            try:
                self.lib.rename_profile(self.profile.id, name)
            except Exception as e:
                self._error(str(e))
            self.reload_profiles()

    def delete_profile(self):
        if not self.profile:
            return
        if QMessageBox.question(self, "Xoá hồ sơ", f"Xoá hồ sơ “{self.profile.name}”?\nẢnh mẫu gốc trên ổ đĩa KHÔNG bị xoá.") \
                != QMessageBox.Yes:
            return
        self.lib.delete_profile(self.profile.id)
        self.profile = None
        self.reload_profiles()

    def backup_current(self):
        if self.profile:
            self._backup([self.profile.id], self.profile.name)

    def backup_all(self):
        ids = [s["id"] for s in self.lib.list_profiles()]
        if ids:
            self._backup(ids, "LoopStyles")

    def _backup(self, ids, name):
        path, _ = QFileDialog.getSaveFileName(self, "Sao lưu hồ sơ", f"{name}.loopstyle", "Loop Style (*.loopstyle)")
        if not path:
            return
        try:
            out = self.lib.export_profiles(ids, path)
            self.status_lbl.setText(f"Đã sao lưu: {out}")
        except Exception as e:
            self._error(str(e))

    def restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "Khôi phục hồ sơ", "", "Loop Style (*.loopstyle)")
        if not path:
            return
        try:
            ps = self.lib.import_profiles(path)
        except Exception as e:
            self._error(str(e))
            return
        self.reload_profiles(ps[0].id if ps else None)
        QMessageBox.information(self, "Khôi phục", "Đã khôi phục: " + ", ".join(p.name for p in ps))

    # ================================================================ ảnh mẫu
    def _need_profile(self) -> bool:
        if self.profile is None:
            QMessageBox.information(self, APP_NAME, "Hãy tạo hoặc chọn một hồ sơ phong cách trước.")
            return False
        return not self.busy

    def add_samples(self):
        if not self._need_profile():
            return
        files, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh mẫu đã chỉnh đẹp", "", IMG_FILTER)
        if files:
            self._add_paths(files)

    def add_folder(self):
        if not self._need_profile():
            return
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục ảnh mẫu")
        if d:
            self._add_paths([d])

    def _add_paths(self, paths):
        pid = self.profile.id
        self._set_busy(True, "Đang nhập ảnh mẫu…")

        def done(rep):
            self._set_busy(False, f"Đã thêm {len(rep['added'])} ảnh")
            msg = [f"Đã thêm: {len(rep['added'])} ảnh"]
            if rep["duplicates"]:
                msg.append(f"Bỏ qua ảnh trùng: {len(rep['duplicates'])}")
            if rep["unsupported"]:
                msg.append(f"Không hỗ trợ: {len(rep['unsupported'])}")
            if rep["errors"]:
                msg.append("Lỗi:\n" + "\n".join(rep["errors"][:10]))
            if rep["added"]:
                msg.append("\nBấm “Phân tích và cập nhật phong cách” để học từ ảnh mới.")
            QMessageBox.information(self, "Nhập ảnh mẫu", "\n".join(msg))
            self.reload_profiles(pid)

        run_task(lambda prog: self.lib.add_samples(pid, paths, prog), done, self._error, self._progress)

    def _selected_sample_ids(self) -> list[str]:
        return [it.data(Qt.UserRole) for it in self.sample_grid.selectedItems()]

    def set_excluded(self, excluded: bool):
        if not self._need_profile():
            return
        ids = self._selected_sample_ids()
        if not ids:
            QMessageBox.information(self, APP_NAME, "Chọn ảnh mẫu trong lưới trước.")
            return
        self.lib.set_excluded(self.profile.id, ids, excluded)
        self.reload_profiles()

    def remove_samples(self):
        if not self._need_profile():
            return
        ids = self._selected_sample_ids()
        if not ids:
            return
        if QMessageBox.question(self, "Xoá ảnh mẫu", f"Xoá {len(ids)} ảnh khỏi hồ sơ?\nFile ảnh gốc không bị xoá.") \
                != QMessageBox.Yes:
            return
        self.lib.remove_samples(self.profile.id, ids)
        self.reload_profiles()

    def relink(self):
        if not self._need_profile():
            return
        d = QFileDialog.getExistingDirectory(self, "Thư mục chứa ảnh mẫu đã di chuyển")
        if d:
            n = self.lib.relink(self.profile.id, d)
            QMessageBox.information(self, APP_NAME, f"Đã tìm lại {n} ảnh mẫu.")
            self.reload_profiles()

    def analyze(self, force: bool):
        if not self._need_profile():
            return
        if not self.profile.samples:
            QMessageBox.information(self, APP_NAME, "Hồ sơ chưa có ảnh mẫu. Hãy thêm ảnh trước.")
            return
        pid = self.profile.id
        self._set_busy(True, "Đang phân tích ảnh mẫu…")

        def done(p):
            self._set_busy(False, "Đã cập nhật phong cách")
            self.reload_profiles(pid)
            errs = [s for s in p.samples if s.status == "error"]
            if errs:
                QMessageBox.warning(self, "Phân tích", f"{len(errs)} ảnh không phân tích được:\n" +
                                    "\n".join(f"{Path(s.path).name}: {s.error}" for s in errs[:8]))
            self.tabs.setCurrentIndex(1)
            if self.work:
                self.work["plan_key"] = None  # hồ sơ đổi -> lập lại kế hoạch chỉnh

        run_task(lambda prog: self.lib.analyze_profile(pid, prog, force=force), done, self._error, self._progress)

    # ================================================================ áp dụng
    def _load_settings_to_controls(self, s: dict):
        s = merge_settings(s)
        for w in [self.strength, *self.group_checks.values(), *self.offsets.values()]:
            w.blockSignals(True)
        self.strength.setValue(int(s["strength"]))
        self.strength_lbl.setText(f"{int(s['strength'])}%")
        for k, c in self.group_checks.items():
            c.setChecked(bool(s["groups"].get(k, True)))
        for k, sl in self.offsets.items():
            sl.setValue(int(round(float(s["offsets"].get(k, 0)) * 100)))
        for w in [self.strength, *self.group_checks.values(), *self.offsets.values()]:
            w.blockSignals(False)

    def _controls_state(self) -> dict:
        return {"profile_id": self.profile_combo.currentData(), "strength": self.strength.value(),
                "groups": {k: c.isChecked() for k, c in self.group_checks.items()},
                "offsets": {k: s.value() / 100.0 for k, s in self.offsets.items()},
                "applied": bool(self.work and self.work.get("applied"))}

    def _commit_state(self):
        st = self._controls_state()
        if not self.history or self.history[-1] != st:
            self.history.append(st)
            self.redo_stack.clear()

    def _restore_state(self, st: dict):
        idx = self.profile_combo.findData(st["profile_id"])
        self.profile_combo.blockSignals(True)
        if idx >= 0:
            self.profile_combo.setCurrentIndex(idx)
        self.profile_combo.blockSignals(False)
        self._load_settings_to_controls({"strength": st["strength"], "groups": st["groups"], "offsets": st["offsets"]})
        if self.work:
            self.work["applied"] = st["applied"]
        self._rerender()

    def undo(self):
        if len(self.history) < 2:
            self.status_lbl.setText("Không còn bước để hoàn tác")
            return
        self.redo_stack.append(self.history.pop())
        self._restore_state(self.history[-1])

    def redo(self):
        if not self.redo_stack:
            return
        st = self.redo_stack.pop()
        self.history.append(st)
        self._restore_state(st)

    def reset_original(self):
        if self.work:
            self.work["applied"] = False
            self._commit_state()
            self._rerender()

    def open_targets(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh cần chỉnh", "", IMG_FILTER)
        files = [f for f in files if is_supported(f)]
        if not files:
            return
        self.batch_paths = files
        self.target_list.clear()
        for f in files:
            it = QListWidgetItem(Path(f).name)
            it.setData(Qt.UserRole, f)
            it.setToolTip(f)
            self.target_list.addItem(it)
        self.target_list.setCurrentRow(0)

    def _on_target_selected(self, cur, _prev):
        if cur is None:
            return
        path = cur.data(Qt.UserRole)
        self._set_busy(True, f"Đang đọc {Path(path).name}…")

        def load():
            li = load_image(path)
            preview = resize_max(li.rgb, PREVIEW_SIDE)
            prep = self.engine.prepare(li)
            return {"path": path, "li": li, "preview": preview, "prep": prep, "plan": None, "plan_key": None,
                    "applied": False}

        def done(work):
            self.work = work
            self._set_busy(False, f"{Path(path).name}: {work['li'].size[0]}×{work['li'].size[1]}px, "
                                  f"{work['li'].bit_depth}-bit · {', '.join(work['prep'].features['conditions']['labels'])}")
            self.compare.set_images(to_qimage(work["preview"]), None)
            self.plan_text.setPlainText("")
            self.history = []
            self.redo_stack = []
            self._commit_state()

        run_task(load, done, self._error)

    def _on_combo_profile(self, _i):
        if self.work:
            self.work["plan_key"] = None
            if self.work.get("applied"):
                self._commit_state()
                self._rerender()

    def _on_offsets_changed(self):
        if self.work:
            self.work["plan_key"] = None
        self._commit_state()
        self._debounce.start()

    def _current_profile(self) -> StyleProfile | None:
        pid = self.profile_combo.currentData()
        if not pid:
            return None
        if self.profile and self.profile.id == pid:
            return self.profile
        return self.lib.get(pid)

    def _settings_from_controls(self, p: StyleProfile) -> dict:
        s = merge_settings(p.settings)
        st = self._controls_state()
        s.update({"strength": st["strength"], "groups": st["groups"], "offsets": st["offsets"]})
        return s

    def _ensure_plan(self) -> bool:
        w = self.work
        p = self._current_profile()
        if p is None:
            raise RuntimeError("Chưa chọn hồ sơ phong cách.")
        s = self._settings_from_controls(p)
        key = (p.id, p.updated_at, tuple(sorted(s["offsets"].items())))
        if w["plan_key"] != key:
            w["plan"] = self.engine.plan(w["prep"], p, s)
            w["plan_key"] = key
            self.plan_text.setPlainText("\n".join(plan_lines(w["plan"])))
        return True

    def apply_style(self):
        if self.work is None:
            QMessageBox.information(self, APP_NAME, "Hãy mở ảnh cần chỉnh trước.")
            return
        try:
            self._ensure_plan()
        except Exception as e:
            self._error(str(e))
            return
        self.work["applied"] = True
        self._commit_state()
        self._rerender()

    def _rerender(self):
        w = self.work
        if w is None:
            return
        if not w.get("applied"):
            self.compare.set_images(to_qimage(w["preview"]), None)
            self.status_lbl.setText("Đang hiển thị ảnh gốc")
            return
        try:
            self._ensure_plan()
        except Exception as e:
            self._error(str(e))
            return
        self._render_token += 1
        token = self._render_token
        strength = self.strength.value() / 100.0
        groups = {k: c.isChecked() for k, c in self.group_checks.items()}
        plan, prep, preview = w["plan"], w["prep"], w["preview"]

        def done(out):
            if token != self._render_token or self.work is not w:
                return  # đã có lần render mới hơn
            self.compare.set_images(to_qimage(preview), to_qimage(out))
            self.status_lbl.setText(f"Xem trước · cường độ {int(strength * 100)}%")

        run_task(lambda: self.engine.render(preview, plan, prep, strength, groups), done, self._error)

    def save_settings(self):
        p = self._current_profile()
        if p is None:
            return
        s = self._settings_from_controls(p)
        self.lib.save_settings(p.id, s, confirm=True)
        self.status_lbl.setText(f"Đã lưu thiết lập vào hồ sơ {p.name}")
        self.reload_profiles(self.profile.id if self.profile else p.id)

    def export_current(self):
        w = self.work
        if w is None or not w.get("applied"):
            QMessageBox.information(self, APP_NAME, "Hãy áp dụng phong cách trước khi xuất.")
            return
        p = self._current_profile()
        src = Path(w["path"])
        ext = ".tif" if w["li"].bit_depth == 16 else ".jpg"
        default = unique_output_path(src.parent / "Loop Style Export", src, p.name.replace(" ", "_"), ext)
        out, _ = QFileDialog.getSaveFileName(self, "Xuất ảnh", str(default), "JPEG (*.jpg);;TIFF (*.tif);;PNG (*.png)")
        if not out:
            return
        strength = self.strength.value() / 100.0
        groups = {k: c.isChecked() for k, c in self.group_checks.items()}
        plan, prep, li = w["plan"], w["prep"], w["li"]
        self._set_busy(True, "Đang xuất ảnh độ phân giải gốc…")

        def job():
            img = self.engine.render(li.rgb, plan, prep, strength, groups)
            return save_image(img, out, source=li, overwrite=Path(out).exists())

        run_task(job, lambda p_: (self._set_busy(False, f"Đã xuất: {p_}")), self._error)

    def export_batch(self):
        if not self.batch_paths:
            QMessageBox.information(self, APP_NAME, "Hãy mở các ảnh cần chỉnh trước.")
            return
        p = self._current_profile()
        if p is None or not p.usable_samples():
            QMessageBox.information(self, APP_NAME, "Hồ sơ chưa được phân tích.")
            return
        d = QFileDialog.getExistingDirectory(self, "Thư mục xuất (không ghi đè ảnh gốc)")
        if not d:
            return
        settings = self._settings_from_controls(p)
        paths = list(self.batch_paths)
        engine = StyleTransferEngine()
        self._set_busy(True, "Đang xuất cả bộ…")

        def job(prog):
            res = {"ok": [], "errors": []}
            for i, path in enumerate(paths):
                prog(i, len(paths), Path(path).name)
                try:
                    li = load_image(path)
                    out, _plan, _ = engine.apply(li, p, settings["strength"] / 100.0, settings["groups"], settings)
                    ext = ".tif" if li.bit_depth == 16 else ".jpg"
                    dst = unique_output_path(d, path, p.name.replace(" ", "_"), ext)
                    save_image(out, dst, source=li)
                    res["ok"].append(str(dst))
                except Exception as e:
                    res["errors"].append(f"{Path(path).name}: {e}")
            prog(len(paths), len(paths), "")
            return res

        def done(res):
            self._set_busy(False, f"Đã xuất {len(res['ok'])} ảnh vào {d}")
            msg = f"Đã xuất {len(res['ok'])}/{len(paths)} ảnh vào:\n{d}"
            if res["errors"]:
                msg += "\n\nLỗi:\n" + "\n".join(res["errors"][:10])
            QMessageBox.information(self, "Xuất cả bộ", msg)

        run_task(job, done, self._error, self._progress)


def _short(v) -> str:
    if isinstance(v, float):
        return f"{v:.3f}"
    if isinstance(v, list):
        return "[" + ", ".join(_short(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {_short(x)}" for k, x in v.items()) + "}"
    if v is None:
        return "–"
    return str(v)


def open_style_learning(parent=None, library: StyleLibrary | None = None) -> StyleLearningWindow:
    """Điểm tích hợp: phần mềm chỉnh ảnh chính gọi hàm này để mở mục “AI Style Learning”."""
    w = StyleLearningWindow(library, parent)
    w.show()
    return w


__all__ = ["StyleLearningWindow", "open_style_learning"]
