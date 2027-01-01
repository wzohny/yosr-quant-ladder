"""Build and write Markdown, JSON, per-row diff, and SVG report bundles."""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .chart import render_svg_chart
from .diff import diff_against_baseline
from .scorers import Scorer


def _pct(v: Optional[float]) -> str:
    return f"{v * 100:.2f}%" if v is not None else "—"


def build_ladder_report(
    eval_rows: Sequence[Mapping[str, Any]],
    preds_by_level: Mapping[str, Mapping[str, str]],
    scorer: Scorer,
    *,
    baseline_level: Optional[str] = None,
    meta_by_level: Optional[Mapping[str, Mapping[str, Any]]] = None,
    smoke_ids: Optional[Sequence[str]] = None,
    noise_check: Optional[Dict[str, Any]] = None,
    extra_comparisons: Optional[Mapping[str, Dict[str, Any]]] = None,
    title: str = "Quantization Ladder Report",
) -> Dict[str, Any]:
    """Score every level, diff against baseline, and return {summary, diffs}."""
    level_names = list(preds_by_level.keys())
    if not level_names:
        raise ValueError("preds_by_level must not be empty")
    base = baseline_level or ("BF16" if "BF16" in preds_by_level else level_names[0])
    if base not in preds_by_level:
        raise ValueError(f"Baseline level {base!r} not found in {level_names}")

    scores_by_level: Dict[str, Dict[str, Dict[str, Any]]] = {}
    agg_by_level: Dict[str, Dict[str, Any]] = {}
    for lvl in level_names:
        preds = preds_by_level[lvl]
        row_map: Dict[str, Dict[str, Any]] = {}
        row_list: List[Dict[str, Any]] = []
        for row in eval_rows:
            rid = str(row["id"])
            sc = scorer.score_row(row, preds.get(rid, ""))
            row_map[rid] = sc
            row_list.append(sc)
        scores_by_level[lvl] = row_map
        agg_by_level[lvl] = scorer.aggregate(row_list)

    diffs = diff_against_baseline(
        eval_rows,
        preds_by_level,
        base,
        scorer,
        scores_by_level=scores_by_level,
    )

    smoke_set = list(smoke_ids) if smoke_ids else []
    levels_summary: List[Dict[str, Any]] = []
    for lvl in level_names:
        meta = dict(meta_by_level.get(lvl, {})) if meta_by_level else {}
        d = diffs[lvl]
        smoke_info = None
        if smoke_set:
            s_exact = sum(1 for sid in smoke_set if scores_by_level[lvl].get(sid, {}).get("exact_ok"))
            s_schema = sum(1 for sid in smoke_set if scores_by_level[lvl].get(sid, {}).get("schema_ok", True))
            smoke_info = {
                "total": len(smoke_set),
                "exact_pass": s_exact,
                "schema_pass": s_schema,
            }
        levels_summary.append({
            "level": lvl,
            "size_mb": meta.get("size_mb"),
            "size_bytes": meta.get("size_bytes"),
            "mean_gen_tok_s": meta.get("mean_gen_tok_s"),
            "throughput_tok_s": meta.get("throughput_tok_s"),
            "wall_s": meta.get("wall_s"),
            "perplexity": meta.get("perplexity"),
            "smoke": smoke_info,
            "metrics": agg_by_level[lvl],
            "vs_baseline": {
                "baseline": base,
                "text_changed": d["text_changed"],
                "semantic_changed": d["semantic_changed"],
                "exact_regressed": d["exact_regressed"],
                "exact_improved": d["exact_improved"],
                "net_exact_delta": d["net_exact_delta"],
                "schema_regressed": d["schema_regressed"],
                "json_regressed": d["json_regressed"],
            },
        })

    summary = {
        "title": title,
        "scorer": scorer.name,
        "eval_rows": len(eval_rows),
        "baseline_level": base,
        "levels": levels_summary,
        "noise_check": noise_check,
        "extra_comparisons": dict(extra_comparisons) if extra_comparisons else None,
    }
    return {"summary": summary, "diffs": diffs}


def render_markdown(summary: Mapping[str, Any]) -> str:
    """Render a clean Markdown report from a ladder summary dict."""
    lines: List[str] = [
        f"# {summary.get('title', 'Quantization Ladder Report')}",
        "",
        f"- **Eval rows:** {summary['eval_rows']}",
        f"- **Baseline:** `{summary['baseline_level']}`",
        f"- **Scorer:** `{summary['scorer']}`",
        "",
        "## Quality vs. Size vs. Speed",
        "",
        "| Level | Size (MB) | Gen tok/s | JSON Valid | Schema Valid | Exact Match | Field F1 | Changed vs Baseline | Exact (-/+) | Perplexity | Smoke (exact) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for lv in summary["levels"]:
        m = lv.get("metrics") or {}
        vb = lv.get("vs_baseline") or {}
        size_s = f"{lv['size_mb']:.1f}" if lv.get("size_mb") is not None else "—"
        tps_s = f"{lv['mean_gen_tok_s']:.1f}" if lv.get("mean_gen_tok_s") is not None else "—"
        ppl_s = f"{lv['perplexity']:.3f}" if lv.get("perplexity") is not None else "—"
        sm = lv.get("smoke")
        smoke_s = f"{sm['exact_pass']}/{sm['total']}" if sm else "—"
        chg_s = f"{vb.get('text_changed', 0)} ({vb.get('semantic_changed', 0)} sem)"
        pm_s = f"-{vb.get('exact_regressed', 0)} / +{vb.get('exact_improved', 0)}"
        lines.append(
            f"| {lv['level']} | {size_s} | {tps_s} | {_pct(m.get('json_valid_rate'))} | "
            f"{_pct(m.get('schema_valid_rate'))} | {_pct(m.get('exact_match_rate'))} | "
            f"{_pct(m.get('field_f1'))} | {chg_s} | {pm_s} | {ppl_s} | {smoke_s} |"
        )

    nc = summary.get("noise_check")
    if nc:
        lines.extend([
            "",
            "## Repeatability / Noise Check",
            "",
            f"- **Level repeated:** `{nc.get('level', 'unknown')}`",
            f"- **Rows with text change run-to-run:** {nc.get('text_changed', 0)} / {nc.get('total_rows', summary['eval_rows'])}",
            f"- **Rows with semantic change:** {nc.get('semantic_changed', 0)}",
        ])

    extras = summary.get("extra_comparisons") or {}
    if extras:
        lines.extend(["", "## Extra Comparisons", ""])
        for name, comp in extras.items():
            lines.append(
                f"- **{name}:** {comp.get('text_changed', 0)} text-changed rows "
                f"({comp.get('semantic_changed', 0)} semantic), "
                f"exact -{comp.get('exact_regressed', 0)} / +{comp.get('exact_improved', 0)}."
            )

    lines.append("")
    return "\n".join(lines)


def write_report_bundle(
    bundle: Mapping[str, Any],
    out_dir: pathlib.Path,
) -> Dict[str, str]:
    """Write report.json, diffs.json, report.md, and chart.svg."""
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = bundle["summary"]
    diffs = bundle["diffs"]

    p_json = out_dir / "report.json"
    p_diffs = out_dir / "diffs.json"
    p_md = out_dir / "report.md"
    p_svg = out_dir / "chart.svg"

    p_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p_diffs.write_text(json.dumps(diffs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p_md.write_text(render_markdown(summary), encoding="utf-8")
    p_svg.write_text(
        render_svg_chart(summary["levels"], title=summary.get("title", "Quantization Ladder")),
        encoding="utf-8",
    )
    return {
        "report_json": str(p_json),
        "diffs_json": str(p_diffs),
        "report_md": str(p_md),
        "chart_svg": str(p_svg),
    }
