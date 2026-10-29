"""Tab ④ Retouch (offscreen): mở ảnh, kéo thanh trượt, undo/redo, về gốc, tự lưu phiên, xuất ảnh."""
from __future__ import annotations

import time

import numpy as np
import pytest

from conftest import file_hash

pytest.importorskip("PySide6")


def _pump(app, seconds, until):
    from PySide6.QtCore import QThreadPool
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        QThreadPool.globalInstance().waitForDone(30)
        if until():
            app.processEvents()
            return True
    return until()


@pytest.fixture
def panel(qapp, lib, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from loop_style.ui.retouch_panel import RetouchPanel
    msgs = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: msgs.append(a[2])))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a: msgs.append(a[2])))
    p = RetouchPanel(lib)
    p.msgs = msgs
    p.resize(1200, 800)
    p.show()
    yield p
    p.close()


def test_retouch_flow(qapp, panel, new_image, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    h0 = file_hash(new_image)
    panel.open_images([str(new_image)])
    assert _pump(qapp, 20, lambda: panel.session is not None and panel.compare.after is not None)
    s = panel.session
    slider = panel.widgets[("light", "exposure")]
    slider.setValue(80)                                    # +0.80 EV
    assert s.params["light"]["exposure"] == pytest.approx(0.8)
    assert _pump(qapp, 20, lambda: not panel.runner.busy and "Phơi sáng" in panel.info.toPlainText())
    panel.widgets[("light", "contrast")].setValue(3000)    # +30
    panel.undo()
    assert s.params["light"]["contrast"] == 0 and panel.widgets[("light", "contrast")].value() == 0
    panel.redo()
    assert s.params["light"]["contrast"] == 30
    panel.reset()
    assert not s.is_modified() and panel.widgets[("light", "exposure")].value() == 0
    panel.undo()
    assert s.is_modified()
    # kéo liên tục 20 lần -> không chạy chồng nhiều render
    for v in range(20):
        panel.widgets[("light", "shadows")].setValue(v * 200)
    assert _pump(qapp, 30, lambda: not panel.runner.busy)
    panel._save_sidecar()
    assert s.sidecar_path().is_file()
    out = tmp_path / "exp" / "o.jpg"
    out.parent.mkdir()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(out), "")))
    panel.export_current()
    assert _pump(qapp, 30, lambda: out.exists() and panel.b_export.isEnabled())
    assert file_hash(new_image) == h0
    assert not panel.msgs


def test_session_restored_when_reopened(qapp, panel, new_image):
    panel.open_images([str(new_image)])
    assert _pump(qapp, 20, lambda: panel.session is not None)
    panel.widgets[("light", "temperature")].setValue(4000)
    panel._save_sidecar()
    first = panel.session
    panel.open_images([str(new_image)])
    assert _pump(qapp, 20, lambda: panel.session is not None and panel.session is not first)
    assert panel.session.params["light"]["temperature"] == 40
    assert "khôi phục" in panel.image_info.text()
    assert np.isclose(panel.widgets[("light", "temperature")].value(), 4000)


def test_brush_strokes_flow(qapp, panel, new_image):
    panel.open_images([str(new_image)])
    assert _pump(qapp, 20, lambda: panel.session is not None and panel.compare.after is not None)
    panel.brush_on.setChecked(True)
    assert panel.compare.brush_enabled
    panel.session.set("cleanup", {"method": "opencv"})
    panel.compare.stroke_finished.emit([[0.5, 0.5], [0.52, 0.5]], 0.02)
    assert len(panel.session.params["cleanup"]["strokes"]) == 1
    assert len(panel.compare.overlay_strokes) == 1
    assert _pump(qapp, 20, lambda: not panel.runner.busy and "1 nét" in panel.info.toPlainText())
    panel.compare.stroke_finished.emit([[0.2, 0.2]], 0.01)
    panel._undo_stroke()
    assert len(panel.session.params["cleanup"]["strokes"]) == 1
    panel.undo()                                            # hoàn tác chung cũng gỡ được nét cọ
    assert len(panel.session.params["cleanup"]["strokes"]) == 2
    panel._clear_strokes()
    assert panel.session.params["cleanup"]["strokes"] == [] and panel.compare.overlay_strokes == []
