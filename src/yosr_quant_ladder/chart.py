"""Zero-dependency standalone SVG chart for quality vs. file size."""
from __future__ import annotations

from html import escape
from typing import Any, Dict, List, Sequence


def render_svg_chart(
    levels: Sequence[Dict[str, Any]],
    *,
    title: str = "Quantization Ladder: Quality vs. Model Size",
    width: int = 860,
    height: int = 420,
) -> str:
    """Render a standalone SVG chart plotting Exact Match, Field F1, and Schema Valid vs. Size (MB)."""
    pad_l, pad_r, pad_t, pad_b = 70, 40, 62, 72
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    pts = [lv for lv in levels if lv.get("size_mb") is not None]
    if not pts:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text x="20" y="40">No level data</text></svg>'

    sizes = [float(lv["size_mb"]) for lv in pts]
    min_x = min(sizes) * 0.88
    max_x = max(sizes) * 1.06
    if max_x <= min_x:
        max_x = min_x + 100.0

    def sx(mb: float) -> float:
        return pad_l + (mb - min_x) / (max_x - min_x) * plot_w

    def sy(pct: float) -> float:
        clamped = max(0.0, min(100.0, pct))
        return pad_t + plot_h - (clamped / 100.0) * plot_h

    series = [
        ("schema_valid_rate", "Schema Valid %", "#10b981", "4,3"),
        ("field_f1", "Field F1 %", "#3b82f6", ""),
        ("exact_match_rate", "Exact Match %", "#f59e0b", ""),
    ]

    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'<text x="{pad_l}" y="30" font-size="17" font-weight="700" fill="#111827">{escape(title)}</text>',
    ]

    for yv in (0, 20, 40, 60, 80, 100):
        yy = sy(yv)
        out.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        out.append(f'<text x="{pad_l - 10}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{yv}%</text>')

    out.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" stroke="#9ca3af" stroke-width="1.2"/>')
    out.append(f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - pad_r}" y2="{pad_t + plot_h}" stroke="#9ca3af" stroke-width="1.2"/>')
    out.append(f'<text x="{pad_l + plot_w / 2:.1f}" y="{height - 14}" text-anchor="middle" font-size="12" fill="#374151">GGUF File Size (MB)</text>')

    lx = pad_l
    for _, label, color, dash in series:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<line x1="{lx}" y1="48" x2="{lx + 22}" y2="48" stroke="{color}" stroke-width="2.5"{dash_attr}/>')
        out.append(f'<circle cx="{lx + 11}" cy="48" r="3.5" fill="{color}"/>')
        out.append(f'<text x="{lx + 28}" y="52" font-size="11.5" fill="#374151">{escape(label)}</text>')
        lx += 140

    ordered = sorted(pts, key=lambda d: float(d["size_mb"]))

    for key, _, color, dash in series:
        coords = []
        for lv in ordered:
            m = lv.get("metrics") or {}
            if key in m and m[key] is not None:
                coords.append((sx(float(lv["size_mb"])), sy(float(m[key]) * 100.0), lv["level"], float(m[key]) * 100.0))
        if not coords:
            continue
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in coords)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.4"{dash_attr} points="{pstr}"/>')
        for x, y, name, val in coords:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{color}" stroke="#ffffff" stroke-width="1.2"/>')
            if key == "exact_match_rate":
                out.append(f'<text x="{x:.1f}" y="{y + 16:.1f}" text-anchor="middle" font-size="10" fill="#92400e">{val:.1f}%</text>')

    for i, lv in enumerate(ordered):
        x = sx(float(lv["size_mb"]))
        y_base = pad_t + plot_h
        out.append(f'<line x1="{x:.1f}" y1="{y_base}" x2="{x:.1f}" y2="{y_base + 5}" stroke="#6b7280"/>')
        y_off = 18 if i % 2 == 0 else 31
        out.append(f'<text x="{x:.1f}" y="{y_base + y_off}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#1f2937">{escape(str(lv["level"]))}</text>')
        out.append(f'<text x="{x:.1f}" y="{y_base + y_off + 12}" text-anchor="middle" font-size="9.5" fill="#6b7280">{float(lv["size_mb"]):.0f} MB</text>')

    out.append("</svg>")
    return "\n".join(out) + "\n"
