"""Per-row diff analysis against a baseline level or between two runs."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .scorers import Scorer


def _try_parse_json(raw: str) -> Tuple[bool, Any]:
    s = raw.strip()
    if not s:
        return False, None
    try:
        return True, json.loads(s)
    except Exception:
        return False, None


def _flatten(obj: Any, prefix: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if isinstance(obj, dict):
        if not obj:
            out[prefix or "$"] = {}
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.update(_flatten(v, p))
    elif isinstance(obj, list):
        if not obj:
            out[prefix or "$"] = []
        for i, v in enumerate(obj):
            p = f"{prefix}[{i}]"
            out.update(_flatten(v, p))
    else:
        out[prefix or "$"] = obj
    return out


def json_field_diffs(raw_a: str, raw_b: str) -> List[Dict[str, Any]]:
    """Return leaf-level JSON field differences between two raw prediction strings."""
    ok_a, obj_a = _try_parse_json(raw_a)
    ok_b, obj_b = _try_parse_json(raw_b)
    if not (ok_a and ok_b):
        return []
    fa = _flatten(obj_a)
    fb = _flatten(obj_b)
    diffs: List[Dict[str, Any]] = []
    for k in sorted(set(fa) | set(fb)):
        va = fa.get(k, "<missing>")
        vb = fb.get(k, "<missing>")
        if va != vb or type(va) is not type(vb):
            diffs.append({"field": k, "baseline": va, "candidate": vb})
    return diffs


def compare_runs(
    eval_rows: Sequence[Mapping[str, Any]],
    preds_a: Mapping[str, str],
    preds_b: Mapping[str, str],
    scorer: Scorer,
    scores_a: Optional[Mapping[str, Mapping[str, Any]]] = None,
    scores_b: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compare two prediction maps (a = baseline, b = candidate) row by row."""
    changed_rows: List[Dict[str, Any]] = []
    text_changed = 0
    semantic_changed = 0
    exact_regressed = 0
    exact_improved = 0
    schema_regressed = 0
    schema_improved = 0
    json_regressed = 0
    json_improved = 0

    for row in eval_rows:
        rid = str(row["id"])
        pa = preds_a.get(rid, "").strip()
        pb = preds_b.get(rid, "").strip()
        sa = dict(scores_a[rid]) if scores_a and rid in scores_a else scorer.score_row(row, pa)
        sb = dict(scores_b[rid]) if scores_b and rid in scores_b else scorer.score_row(row, pb)

        raw_diff = pa != pb
        ok_a, obj_a = _try_parse_json(pa)
        ok_b, obj_b = _try_parse_json(pb)
        if ok_a and ok_b:
            sem_diff = obj_a != obj_b
        else:
            sem_diff = raw_diff

        if raw_diff:
            text_changed += 1
        if sem_diff:
            semantic_changed += 1

        ea, eb = bool(sa.get("exact_ok")), bool(sb.get("exact_ok"))
        if ea and not eb:
            exact_regressed += 1
        elif not ea and eb:
            exact_improved += 1

        if "schema_ok" in sa and "schema_ok" in sb:
            sca, scb = bool(sa["schema_ok"]), bool(sb["schema_ok"])
            if sca and not scb:
                schema_regressed += 1
            elif not sca and scb:
                schema_improved += 1

        if "json_ok" in sa and "json_ok" in sb:
            ja, jb = bool(sa["json_ok"]), bool(sb["json_ok"])
            if ja and not jb:
                json_regressed += 1
            elif not ja and jb:
                json_improved += 1

        if raw_diff or ea != eb:
            entry: Dict[str, Any] = {
                "id": rid,
                "language": row.get("language"),
                "source": row.get("source"),
                "category": row.get("category"),
                "text_changed": raw_diff,
                "semantic_changed": sem_diff,
                "baseline_exact": ea,
                "candidate_exact": eb,
                "baseline_schema": sa.get("schema_ok"),
                "candidate_schema": sb.get("schema_ok"),
                "baseline_json": sa.get("json_ok"),
                "candidate_json": sb.get("json_ok"),
                "field_diffs": json_field_diffs(pa, pb),
                "baseline_pred": pa,
                "candidate_pred": pb,
            }
            changed_rows.append(entry)

    return {
        "total_rows": len(eval_rows),
        "text_changed": text_changed,
        "semantic_changed": semantic_changed,
        "exact_regressed": exact_regressed,
        "exact_improved": exact_improved,
        "net_exact_delta": exact_improved - exact_regressed,
        "schema_regressed": schema_regressed,
        "schema_improved": schema_improved,
        "json_regressed": json_regressed,
        "json_improved": json_improved,
        "changed_rows": changed_rows,
    }


def diff_against_baseline(
    eval_rows: Sequence[Mapping[str, Any]],
    preds_by_level: Mapping[str, Mapping[str, str]],
    baseline_level: str,
    scorer: Scorer,
    scores_by_level: Optional[Mapping[str, Mapping[str, Mapping[str, Any]]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Diff every level in preds_by_level against baseline_level."""
    base_preds = preds_by_level[baseline_level]
    base_scores = scores_by_level.get(baseline_level) if scores_by_level else None
    out: Dict[str, Dict[str, Any]] = {}
    for level, preds in preds_by_level.items():
        if level == baseline_level:
            out[level] = {
                "total_rows": len(eval_rows),
                "text_changed": 0,
                "semantic_changed": 0,
                "exact_regressed": 0,
                "exact_improved": 0,
                "net_exact_delta": 0,
                "schema_regressed": 0,
                "schema_improved": 0,
                "json_regressed": 0,
                "json_improved": 0,
                "changed_rows": [],
            }
        else:
            lvl_scores = scores_by_level.get(level) if scores_by_level else None
            out[level] = compare_runs(
                eval_rows,
                base_preds,
                preds,
                scorer,
                scores_a=base_scores,
                scores_b=lvl_scores,
            )
    return out
