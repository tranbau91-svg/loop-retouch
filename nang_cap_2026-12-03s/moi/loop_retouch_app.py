#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Loop Retouch – mở phần mềm trong CỬA SỔ ỨNG DỤNG RIÊNG (WebKit của macOS qua pywebview), không cần trình duyệt.
Máy chủ nội bộ chỉ nghe 127.0.0.1 ở một cổng trống ngẫu nhiên; đóng cửa sổ là tắt phần mềm."""
import os
import sys

THU_MUC_GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC_GOC)
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

import webview  # noqa: E402

import loop_retouch as lr  # noqa: E402


class Api:
    """Hàm Python mà giao diện gọi được qua window.pywebview.api (hộp thoại gốc của macOS)."""

    def __init__(self):
        self.cua_so = None

    def chon_thu_muc(self, nhac="Chọn thư mục"):
        kq = self.cua_so.create_file_dialog(webview.FOLDER_DIALOG)
        return kq[0] if kq else ""

    def chon_tep(self, nhac="Chọn file", loai="Loop AI Culling (*.json)"):
        kq = self.cua_so.create_file_dialog(webview.OPEN_DIALOG, file_types=(loai, "Tất cả (*.*)"))
        return (kq[0] if isinstance(kq, (list, tuple)) else kq) if kq else ""


def giu_may_thuc():
    """[XUA-03] Loop còn mở thì máy VÀ màn hình không tự ngủ (tắt màn hình thì không lái / chụp được Evoto) và macOS không làm chậm Loop khi ở nền. Thoát là hết."""
    giu = []
    try:
        from Foundation import NSProcessInfo
        giu.append(NSProcessInfo.processInfo().beginActivityWithOptions_reason_(0x00FFFFFF, "Loop Retouch dang lam viec"))
    except Exception:                              # noqa: BLE001
        pass
    try:
        import subprocess
        giu.append(subprocess.Popen(["/usr/bin/caffeinate", "-d", "-i", "-m", "-s", "-w", str(os.getpid())]))
    except OSError:
        pass
    return giu


def main():
    giu = giu_may_thuc()                           # noqa: F841 – giữ tham chiếu tới khi thoát
    _, cong = lr.khoi_dong(0)
    api = Api()
    api.cua_so = webview.create_window(
        "Loop Retouch", f"http://127.0.0.1:{cong}/", js_api=api, width=1600, height=1000,
        min_size=(1180, 720), background_color="#161818", text_select=False)
    webview.start(debug="--debug" in sys.argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
