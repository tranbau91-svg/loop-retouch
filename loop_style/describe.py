"""Diễn giải đặc trưng/kế hoạch chỉnh sang tiếng Việt cho giao diện và dòng lệnh."""
from __future__ import annotations

from .engine import AdjustmentPlan
from .profile import GROUPS, StyleProfile, agg_get

# (nhóm, khoá, chỉ số, nhãn, đơn vị/ghi chú)
FEATURE_ROWS = [
    ("Ánh sáng", "light.L_mean", None, "Độ sáng trung bình L*", "0–100"),
    ("Ánh sáng", "light.L_pct", 4, "Độ sáng trung vị (key)", "L*"),
    ("Ánh sáng", "light.L_pct", 0, "Điểm đen (p1)", "L*"),
    ("Ánh sáng", "light.L_pct", 8, "Điểm trắng (p99)", "L*"),
    ("Ánh sáng", "light.L_std", None, "Tương phản toàn cục (độ lệch chuẩn L*)", ""),
    ("Ánh sáng", "light.dynamic_range", None, "Dải tương phản p1–p99", "L*"),
    ("Ánh sáng", "light.local_contrast", None, "Tương phản cục bộ (clarity)", ""),
    ("Ánh sáng", "light.clip_high", None, "Tỉ lệ cháy sáng", "tỉ lệ"),
    ("Ánh sáng", "light.clip_low", None, "Tỉ lệ bệt đen", "tỉ lệ"),
    ("Màu sắc", "color.lab_mean", 1, "a* trung bình (+đỏ / −xanh lá)", ""),
    ("Màu sắc", "color.lab_mean", 2, "b* trung bình (+ấm / −lạnh)", ""),
    ("Màu sắc", "color.neutral.a", None, "Ám màu vùng trung tính a*", ""),
    ("Màu sắc", "color.neutral.b", None, "Ám màu vùng trung tính b*", ""),
    ("Màu sắc", "color.chroma_mean", None, "Độ đậm màu trung bình (chroma)", ""),
    ("Màu sắc", "color.hsv_sat_mean", None, "Độ bão hoà HSV", "0–1"),
    ("Màu sắc", "color.colorfulness", None, "Colorfulness (Hasler–Süsstrunk)", ""),
    ("Color grading", "color.grading.shadows.a", None, "Vùng tối a*", ""),
    ("Color grading", "color.grading.shadows.b", None, "Vùng tối b*", ""),
    ("Color grading", "color.grading.midtones.a", None, "Trung tính a*", ""),
    ("Color grading", "color.grading.midtones.b", None, "Trung tính b*", ""),
    ("Color grading", "color.grading.highlights.a", None, "Vùng sáng a*", ""),
    ("Color grading", "color.grading.highlights.b", None, "Vùng sáng b*", ""),
    ("Da người", "skin.L", None, "Độ sáng da L*", ""),
    ("Da người", "skin.a", None, "Da a* (hồng)", ""),
    ("Da người", "skin.b", None, "Da b* (vàng)", ""),
    ("Da người", "skin.hue", None, "Hue da", "độ"),
    ("Da người", "skin.L_std", None, "Độ đồng đều sáng da (càng nhỏ càng đều)", ""),
    ("Da người", "skin.texture", None, "Chi tiết bề mặt da (càng nhỏ càng mịn)", ""),
    ("Vùng màu", "regions.green.hue", None, "Hue xanh lá", "độ"),
    ("Vùng màu", "regions.green.chroma", None, "Độ đậm xanh lá", ""),
    ("Vùng màu", "regions.sky.hue", None, "Hue bầu trời", "độ"),
    ("Vùng màu", "regions.sky.chroma", None, "Độ đậm bầu trời", ""),
    ("Vùng màu", "regions.white.L", None, "Độ sáng vùng trắng / váy", "L*"),
    ("Vùng màu", "regions.white.b", None, "Ám màu vùng trắng b*", ""),
    ("Độ nét", "detail.sharpness", None, "Độ nét (phương sai Laplacian)", ""),
    ("Độ nét", "detail.micro_contrast", None, "Tương phản vi mô", ""),
    ("Độ nét", "detail.noise_sigma", None, "Nhiễu ước lượng (Immerkær)", "thang 0–255"),
]


def fmt(v, nd=2) -> str:
    if v is None:
        return "–"
    if isinstance(v, float) and abs(v) < 0.01 and v != 0:
        return f"{v:.4f}"
    return f"{v:.{nd}f}"


def feature_rows(p: StyleProfile) -> list[tuple[str, str, str, str, str]]:
    """(nhóm, nhãn, median, khoảng p25–p75, số ảnh) cho những chỉ số đo được."""
    out = []
    for grp, key, idx, label, unit in FEATURE_ROWS:
        med = agg_get(p.aggregate, key, idx)
        if med is None:
            continue
        p25, p75 = agg_get(p.aggregate, key, idx, "p25"), agg_get(p.aggregate, key, idx, "p75")
        n = p.aggregate[key]["n"]
        out.append((grp, label + (f" ({unit})" if unit else ""), fmt(med), f"{fmt(p25)} – {fmt(p75)}", str(n)))
    return out


def plan_lines(plan: AdjustmentPlan) -> list[str]:
    L = []
    m = plan.matching
    if m:
        how = "ưu tiên ảnh mẫu cùng điều kiện chụp" if m["mode"] == "condition" else "dùng toàn bộ ảnh mẫu"
        L.append(f"Đối chiếu: {how} (tương đương {m['effective_samples']} / {m['n_samples']} ảnh). "
                 f"Ảnh mới: {', '.join(m.get('input_labels', []))}")
    if plan.tone:
        pairs = [f"{x:.0f}→{y:.0f}" for x, y in zip(plan.tone["x"][1:-1], plan.tone["y"][1:-1])]
        L.append(f"{GROUPS['tone']}: đường cong L* " + ", ".join(pairs))
    if plan.white_balance:
        L.append(f"{GROUPS['white_balance']}: a* {plan.white_balance['da']:+.1f}, b* {plan.white_balance['db']:+.1f}")
    if plan.grading:
        L.append(f"{GROUPS['grading']}: " + "; ".join(
            f"{n} a*{v[0]:+.1f} b*{v[1]:+.1f}" for n, v in
            zip(("tối", "trung", "sáng"), (plan.grading["shadows"], plan.grading["midtones"], plan.grading["highlights"]))))
    if plan.saturation:
        L.append(f"{GROUPS['saturation']}: ×{plan.saturation['factor']:.2f} (vibrance, da được bảo vệ)")
    if plan.skin:
        L.append(f"{GROUPS['skin']}: L* {plan.skin['dL']:+.1f}, a* {plan.skin['da']:+.1f}, b* {plan.skin['db']:+.1f}"
                 + ("" if plan.skin.get("reliable") else " (ước lượng, áp dụng nhẹ)"))
    else:
        L.append(f"{GROUPS['skin']}: không chỉnh (không phát hiện da hoặc hồ sơ chưa có dữ liệu da)")
    for key in ("greens", "sky"):
        rp = getattr(plan, key)
        if rp:
            L.append(f"{GROUPS[key]}: hue {rp['dhue']:+.1f}°, chroma ×{rp['chroma']:.2f}, L* {rp['dL']:+.1f}")
    if plan.whites:
        L.append(f"{GROUPS['whites']}: a* {plan.whites['da']:+.1f}, b* {plan.whites['db']:+.1f}, "
                 f"giới hạn chroma {plan.whites['max_chroma']:.0f}, chống cháy sáng")
    if plan.detail:
        L.append(f"{GROUPS['detail']}: {plan.detail['amount'] * 100:+.0f}%")
    L.extend("⚠ " + n for n in plan.notes)
    return L
