"""StyleLibrary: thao tác nghiệp vụ trên hồ sơ phong cách (tạo, thêm/xoá/loại ảnh mẫu, phân tích, sao lưu,
khôi phục, tìm lại ảnh mẫu bị di chuyển). Không bao giờ sửa hoặc xoá ảnh mẫu gốc."""
from __future__ import annotations

import json
import logging
import os
import shutil
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Iterable

from .analyzer import StyleAnalyzer
from .config import ANALYZER_VERSION, APP_VERSION, THUMB_SIDE, is_supported, thumbs_dir
from .image_io import ImageLoadError, file_fingerprint, load_image, make_thumbnail
from .profile import Sample, StyleProfile, build_profile, merge_settings, now_iso
from .storage import ProfileStore, StorageError

log = logging.getLogger(__name__)
Progress = Callable[[int, int, str], None]
BACKUP_FORMAT = "loopstyle-1"


class LibraryError(Exception):
    pass


def expand_paths(paths: Iterable[str | Path]) -> list[Path]:
    """Mở rộng thư mục thành danh sách file ảnh (đệ quy), giữ nguyên file lẻ."""
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out.extend(sorted(q for q in p.rglob("*") if q.is_file() and is_supported(q)))
        else:
            out.append(p)
    return out


class StyleLibrary:
    def __init__(self, store: ProfileStore | None = None, workers: int | None = None):
        self.store = store or ProfileStore()
        self.workers = workers or max(1, min(4, (os.cpu_count() or 4) - 2))

    # ------------------------------------------------------------ hồ sơ
    def list_profiles(self) -> list[dict]:
        return self.store.list_profiles()

    def get(self, profile_id: str) -> StyleProfile:
        return self.store.load(profile_id)

    def create_profile(self, name: str, description: str = "") -> StyleProfile:
        name = (name or "").strip()
        if not name:
            raise LibraryError("Tên hồ sơ không được để trống.")
        if self.store.name_exists(name):
            raise LibraryError(f"Đã có hồ sơ tên '{name}'.")
        p = StyleProfile(name=name, description=description)
        self.store.save(p)
        return p

    def rename_profile(self, profile_id: str, name: str) -> StyleProfile:
        name = (name or "").strip()
        if not name:
            raise LibraryError("Tên hồ sơ không được để trống.")
        if self.store.name_exists(name, exclude_id=profile_id):
            raise LibraryError(f"Đã có hồ sơ tên '{name}'.")
        p = self.get(profile_id)
        p.name = name
        p.updated_at = now_iso()
        self.store.save(p)
        return p

    def delete_profile(self, profile_id: str) -> None:
        """Xoá hồ sơ khỏi database + thumbnail của nó. Ảnh mẫu gốc KHÔNG bị đụng tới."""
        try:
            p = self.get(profile_id)
        except StorageError:
            return
        self.store.delete(profile_id)
        for s in p.samples:
            self._remove_thumb(s)

    def save_settings(self, profile_id: str, settings: dict, confirm: bool = False) -> StyleProfile:
        p = self.get(profile_id)
        p.settings = merge_settings(settings)
        if confirm:
            p.settings["confirmed"] = True
            p.settings["confirmed_at"] = now_iso()
        p.updated_at = now_iso()
        self.store.save(p)
        return p

    # ------------------------------------------------------------ ảnh mẫu
    def add_samples(self, profile_id: str, paths: Iterable[str | Path], progress: Progress | None = None) -> dict:
        """Thêm ảnh mẫu (chưa phân tích). Trả về báo cáo: added / duplicates / unsupported / errors."""
        p = self.get(profile_id)
        files = expand_paths(paths)
        known_fp = {s.fingerprint for s in p.samples}
        known_path = {os.path.normcase(os.path.abspath(s.path)) for s in p.samples}
        rep = {"added": [], "duplicates": [], "unsupported": [], "errors": []}
        for i, f in enumerate(files):
            if progress:
                progress(i, len(files), f.name)
            if not is_supported(f):
                rep["unsupported"].append(str(f))
                continue
            ap = os.path.abspath(f)
            try:
                if not f.is_file():
                    raise ImageLoadError("Không tìm thấy file")
                fp = file_fingerprint(f)
                if fp in known_fp or os.path.normcase(ap) in known_path:
                    rep["duplicates"].append(str(f))
                    continue
                li = load_image(f, max_side=THUMB_SIDE * 2)  # đồng thời kiểm tra ảnh có đọc được không
                s = Sample(path=ap, fingerprint=fp)
                s.thumb = str(make_thumbnail(li.rgb, thumbs_dir() / p.id / f"{s.id}.jpg", THUMB_SIDE))
                s.width, s.height = li.full_size or li.size
                p.samples.append(s)
                known_fp.add(fp)
                known_path.add(os.path.normcase(ap))
                rep["added"].append(str(f))
            except (ImageLoadError, OSError) as e:
                rep["errors"].append(f"{f.name}: {e}")
        if progress:
            progress(len(files), len(files), "")
        if rep["added"]:
            p.status = "needs_analysis"
            p.updated_at = now_iso()
            self.store.save(p)
        return rep

    def set_excluded(self, profile_id: str, sample_ids: Iterable[str], excluded: bool) -> StyleProfile:
        p = self.get(profile_id)
        ids = set(sample_ids)
        for s in p.samples:
            if s.id in ids:
                s.excluded = excluded
        build_profile(p)  # loại/khôi phục mẫu -> tổng hợp lại ngay từ đặc trưng đã có
        self.store.save(p)
        return p

    def remove_samples(self, profile_id: str, sample_ids: Iterable[str]) -> StyleProfile:
        p = self.get(profile_id)
        ids = set(sample_ids)
        for s in [s for s in p.samples if s.id in ids]:
            self._remove_thumb(s)
        p.samples = [s for s in p.samples if s.id not in ids]
        build_profile(p)
        self.store.save(p)
        return p

    def _remove_thumb(self, s: Sample) -> None:
        if s.thumb and Path(s.thumb).is_file() and Path(s.thumb).resolve().is_relative_to(thumbs_dir().resolve()):
            try:
                Path(s.thumb).unlink()
            except OSError:
                pass

    def refresh_missing(self, p: StyleProfile) -> int:
        """Đánh dấu ảnh mẫu bị di chuyển/xoá (status=missing). Đặc trưng đã đo vẫn được giữ."""
        n = 0
        for s in p.samples:
            exists = Path(s.path).is_file()
            if not exists and s.status != "missing":
                s.status = "missing"
                n += 1
            elif exists and s.status == "missing":
                s.status = "ok" if s.features is not None else "pending"
        return n

    def relink(self, profile_id: str, folder: str | Path) -> int:
        """Tìm lại ảnh mẫu bị di chuyển trong `folder` theo tên file + dấu vân tay nội dung."""
        p = self.get(profile_id)
        self.refresh_missing(p)
        missing = {Path(s.path).name.lower(): s for s in p.samples if s.status == "missing"}
        if not missing:
            return 0
        found = 0
        for f in Path(folder).rglob("*"):
            s = missing.get(f.name.lower())
            if s is None or not f.is_file():
                continue
            try:
                if file_fingerprint(f) == s.fingerprint:
                    s.path = str(f.resolve())
                    s.status = "ok" if s.features is not None else "pending"
                    found += 1
                    del missing[f.name.lower()]
            except OSError:
                continue
        if found:
            build_profile(p)
            self.store.save(p)
        return found

    # ------------------------------------------------------------ phân tích
    def analyze_profile(self, profile_id: str, progress: Progress | None = None, force: bool = False,
                        cancel: Callable[[], bool] | None = None) -> StyleProfile:
        """Phân tích các ảnh mẫu chưa phân tích (hoặc tất cả nếu force) rồi tổng hợp lại hồ sơ."""
        p = self.get(profile_id)
        self.refresh_missing(p)
        todo = []
        for s in p.samples:
            if s.excluded or s.status == "missing":
                continue
            if not force and s.features is not None and s.analyzer_version == ANALYZER_VERSION and s.status == "ok":
                try:
                    if file_fingerprint(s.path) == s.fingerprint:
                        continue  # ảnh không đổi -> dùng lại đặc trưng đã đo
                except OSError:
                    pass
            todo.append(s)
        analyzer = StyleAnalyzer()

        def work(s: Sample):
            if cancel and cancel():
                return s, None, "cancelled"
            try:
                li = load_image(s.path, max_side=1600)
                feats = analyzer.analyze_loaded(li)
                return s, (feats, file_fingerprint(s.path)), None
            except Exception as e:  # ảnh lỗi không được làm hỏng cả hồ sơ
                log.exception("Phân tích lỗi %s", s.path)
                return s, None, str(e)

        done = 0
        if progress:
            progress(0, len(todo), "")
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            for s, res, err in ex.map(work, todo):
                done += 1
                if err == "cancelled":
                    continue
                if err:
                    s.status, s.error = "error", err
                else:
                    s.features, s.fingerprint = res
                    s.status, s.error = "ok", None
                    s.analyzed_at = now_iso()
                    s.analyzer_version = ANALYZER_VERSION
                if progress:
                    progress(done, len(todo), Path(s.path).name)
        try:
            build_profile(p)
        except Exception as e:
            log.exception("Tổng hợp hồ sơ lỗi")
            p.status, p.error = "error", str(e)
        self.store.save(p)
        return p

    # ------------------------------------------------------------ sao lưu / khôi phục
    def export_profiles(self, profile_ids: Iterable[str], out_path: str | Path, include_thumbs: bool = True) -> Path:
        """Ghi file .loopstyle (zip) gồm hồ sơ + đặc trưng + đường dẫn ảnh mẫu (+ thumbnail nhỏ, tuỳ chọn)."""
        out = Path(out_path)
        if out.suffix.lower() != ".loopstyle":
            out = out.with_suffix(".loopstyle")
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".loopstyle.part")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            ids = list(profile_ids)
            z.writestr("manifest.json", json.dumps({"format": BACKUP_FORMAT, "app_version": APP_VERSION,
                                                    "created_at": now_iso(), "profiles": ids}))
            for pid in ids:
                p = self.get(pid)
                d = p.to_dict()
                for s in d["samples"]:
                    th = s.get("thumb")
                    s["thumb"] = None
                    if include_thumbs and th and Path(th).is_file():
                        arc = f"thumbs/{p.id}/{s['id']}.jpg"
                        z.write(th, arc)
                        s["thumb"] = arc
                z.writestr(f"profiles/{p.id}.json", json.dumps(d, ensure_ascii=False))
        shutil.move(tmp, out)
        return out

    def import_profiles(self, backup_path: str | Path) -> list[StyleProfile]:
        """Khôi phục hồ sơ từ .loopstyle. Trùng tên -> thêm hậu tố; luôn tạo ID mới để không ghi đè hồ sơ đang có."""
        import uuid
        out = []
        try:
            z = zipfile.ZipFile(backup_path)
        except (zipfile.BadZipFile, OSError) as e:
            raise LibraryError(f"File sao lưu không hợp lệ: {e}") from e
        with z:
            try:
                man = json.loads(z.read("manifest.json"))
            except KeyError as e:
                raise LibraryError("File sao lưu thiếu manifest.json") from e
            if man.get("format") != BACKUP_FORMAT:
                raise LibraryError(f"Định dạng sao lưu không hỗ trợ: {man.get('format')}")
            for pid in man.get("profiles", []):
                d = json.loads(z.read(f"profiles/{pid}.json"))
                p = StyleProfile.from_dict(d)
                p.id = uuid.uuid4().hex[:12]
                base, k = p.name, 2
                while self.store.name_exists(p.name):
                    p.name = f"{base} ({k})"
                    k += 1
                for s in p.samples:
                    s.id = uuid.uuid4().hex[:12]   # ID mẫu là khoá chính toàn cục -> cấp mới
                    arc = s.thumb
                    s.thumb = None
                    if arc and arc in z.namelist():
                        dst = thumbs_dir() / p.id / f"{s.id}.jpg"
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(z.read(arc))
                        s.thumb = str(dst)
                self.refresh_missing(p)
                build_profile(p)
                self.store.save(p)
                out.append(p)
        return out
