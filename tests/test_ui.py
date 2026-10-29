"""Giao diện (chạy offscreen): mở cửa sổ, chọn hồ sơ, áp dụng, hoàn tác, về ảnh gốc, xuất ảnh."""
from __future__ import annotations

import time

import pytest

pytest.importorskip("PySide6")


def _pump(app, seconds=1.5, until=None):
    from PySide6.QtCore import QThreadPool
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        QThreadPool.globalInstance().waitForDone(30)
        if until and until():
            app.processEvents()
            return True
    return until() if until else True


@pytest.fixture
def window(qapp, lib, warm_refs, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from loop_style.ui.style_window import StyleLearningWindow
    msgs = []
    for n in ("warning", "information"):
        monkeypatch.setattr(QMessageBox, n, staticmethod(lambda *a, n=n: msgs.append((n, a[2] if len(a) > 2 else ""))))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    p = lib.create_profile("Loop Film Warm")
    lib.add_samples(p.id, warm_refs)
    lib.analyze_profile(p.id)
    lib.create_profile("Loop Outdoor Green")
    w = StyleLearningWindow(lib)
    w.msgs = msgs
    w.show()
    yield w
    w.close()


def test_window_lists_profiles_and_features(qapp, window):
    assert window.profile_list.count() == 2
    assert window.profile_combo.count() == 2
    window.profile_list.setCurrentRow([window.profile_list.item(i).text().startswith("Loop Film Warm")
                                       for i in range(2)].index(True))
    _pump(qapp, 0.2)
    assert window.sample_grid.count() == 8
    assert window.feat_tree.topLevelItemCount() > 3
    assert "Độ tin cậy" in window.conf_lbl.text()


def test_apply_undo_reset_export(qapp, window, new_image, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFileDialog, QListWidgetItem
    from loop_style.image_io import load_image
    idx = window.profile_combo.findText("Loop Film Warm")
    window.profile_combo.setCurrentIndex(idx)
    window.batch_paths = [str(new_image)]
    it = QListWidgetItem(new_image.name)
    it.setData(Qt.UserRole, str(new_image))
    window.target_list.addItem(it)
    window.target_list.setCurrentRow(0)
    assert _pump(qapp, 20, lambda: window.work is not None)
    window.apply_style()
    assert _pump(qapp, 20, lambda: window.compare.after is not None)
    assert "Tông sáng" in window.plan_text.toPlainText()
    window.strength.setValue(30)
    window._commit_state()
    window.undo()
    assert window.strength.value() == 80
    window.redo()
    assert window.strength.value() == 30
    window.reset_original()
    assert window.work["applied"] is False
    window.undo()
    assert window.work["applied"] is True
    out = tmp_path / "exp" / "new_style.jpg"
    out.parent.mkdir()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(out), "")))
    window.export_current()
    assert _pump(qapp, 30, lambda: out.exists() and not window.busy)
    assert load_image(out).size == load_image(new_image).size
    assert not [m for m in window.msgs if m[0] == "warning"]
