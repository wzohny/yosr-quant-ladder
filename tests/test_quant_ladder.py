"""Unit tests for yosr-quant-ladder."""
from __future__ import annotations

import json
import pathlib

from yosr_quant_ladder import (
    ExactScorer,
    build_ladder_report,
    compare_runs,
    format_prompt,
    get_scorer,
    json_field_diffs,
    register_scorer,
    render_markdown,
    render_svg_chart,
)
from yosr_quant_ladder.cli import main as cli_main

SAMPLE_SCHEMA = {
    "type": "object",
    "properties": {
        "vendor": {"type": "string"},
        "amount": {"type": "number"},
        "date": {"type": ["string", "null"]},
    },
    "required": ["vendor", "amount", "date"],
    "additionalProperties": False,
}

EVAL_ROWS = [
    {
        "id": "r1",
        "language": "en",
        "source": "test",
        "category": "invoice",
        "schema": SAMPLE_SCHEMA,
        "document": "Acme Corp billed $42.50 on 2026-05-01.",
        "extraction": {"vendor": "Acme Corp", "amount": 42.5, "date": "2026-05-01"},
        "messages": [
            {"role": "system", "content": "Extract JSON."},
            {"role": "user", "content": "Schema: {}\nDocument: Acme"},
        ],
    },
    {
        "id": "r2",
        "language": "ar",
        "source": "test",
        "category": "receipt",
        "schema": SAMPLE_SCHEMA,
        "document": "فاتورة من شركة النور بمبلغ 100 ريال.",
        "extraction": {"vendor": "شركة النور", "amount": 100, "date": None},
        "messages": [
            {"role": "system", "content": "Extract JSON."},
            {"role": "user", "content": "Schema: {}\nDocument: النور"},
        ],
    },
]


def test_format_prompt_qwen35():
    p = format_prompt(EVAL_ROWS[0], template="qwen35-nothink")
    assert "<|im_start|>system\nExtract JSON.<|im_end|>" in p
    assert p.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")


def test_json_field_diffs():
    a = json.dumps({"vendor": "Acme", "amount": 42.5, "date": "2026-05-01"})
    b = json.dumps({"vendor": "ACME", "amount": 42.5, "date": None})
    diffs = json_field_diffs(a, b)
    assert [d["field"] for d in diffs] == ["date", "vendor"]


def test_json_kit_scorer_and_diff():
    scorer = get_scorer("json-kit")
    bf16 = {
        "r1": json.dumps({"vendor": "Acme Corp", "amount": 42.5, "date": "2026-05-01"}),
        "r2": json.dumps({"vendor": "شركة النور", "amount": 100, "date": None}),
    }
    q4 = {
        "r1": json.dumps({"vendor": "Acme Corp", "amount": 42.5, "date": "2026-05-01"}),
        "r2": json.dumps({"vendor": "النور", "amount": 100, "date": None}),
    }
    q2 = {
        "r1": "not json",
        "r2": json.dumps({"vendor": "النور", "amount": "100", "date": None}),
    }
    bundle = build_ladder_report(
        EVAL_ROWS,
        {"BF16": bf16, "Q4_K_M": q4, "Q2_K": q2},
        scorer,
        meta_by_level={
            "BF16": {"size_mb": 1500.0, "mean_gen_tok_s": 40.0, "perplexity": 4.1},
            "Q4_K_M": {"size_mb": 510.0, "mean_gen_tok_s": 65.0, "perplexity": 4.4},
            "Q2_K": {"size_mb": 340.0, "mean_gen_tok_s": 72.0, "perplexity": 6.8},
        },
        smoke_ids=["r1", "r2"],
    )
    lvls = {x["level"]: x for x in bundle["summary"]["levels"]}
    assert lvls["BF16"]["metrics"]["exact_match_rate"] == 1.0
    assert lvls["Q4_K_M"]["vs_baseline"]["text_changed"] == 1
    assert lvls["Q4_K_M"]["vs_baseline"]["exact_regressed"] == 1
    assert lvls["Q4_K_M"]["smoke"] == {"total": 2, "exact_pass": 1, "schema_pass": 2}
    assert lvls["Q2_K"]["vs_baseline"]["json_regressed"] == 1
    assert lvls["Q2_K"]["vs_baseline"]["schema_regressed"] == 2

    md = render_markdown(bundle["summary"])
    assert "| BF16 |" in md and "| Q4_K_M |" in md and "1/2" in md
    svg = render_svg_chart(bundle["summary"]["levels"])
    assert "<svg" in svg and "Q4_K_M" in svg and "</svg>" in svg


def test_exact_scorer_and_custom_registration():
    register_scorer("dummy-exact", ExactScorer)
    sc = get_scorer("dummy-exact")
    row = {"id": "x", "expected": "hello"}
    assert sc.score_row(row, " hello ")["exact_ok"] is True
    assert sc.score_row(row, "world")["exact_ok"] is False


def test_compare_runs_noise_check():
    scorer = get_scorer("json-kit")
    preds = {
        "r1": json.dumps({"vendor": "Acme Corp", "amount": 42.5, "date": "2026-05-01"}),
        "r2": json.dumps({"vendor": "شركة النور", "amount": 100, "date": None}),
    }
    res = compare_runs(EVAL_ROWS, preds, preds, scorer)
    assert res["text_changed"] == 0
    assert res["semantic_changed"] == 0
    assert res["changed_rows"] == []


def test_cli_score_and_diff(tmp_path: pathlib.Path):
    eval_p = tmp_path / "eval.jsonl"
    eval_p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in EVAL_ROWS) + "\n", encoding="utf-8")

    p_bf16 = tmp_path / "bf16.jsonl"
    p_bf16.write_text(
        json.dumps({"id": "r1", "prediction": json.dumps(EVAL_ROWS[0]["extraction"])}) + "\n"
        + json.dumps({"id": "r2", "prediction": json.dumps(EVAL_ROWS[1]["extraction"], ensure_ascii=False)}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    p_q4 = tmp_path / "q4.jsonl"
    p_q4.write_text(
        json.dumps({"id": "r1", "prediction": json.dumps(EVAL_ROWS[0]["extraction"])}) + "\n"
        + json.dumps({"id": "r2", "prediction": json.dumps({"vendor": "النور", "amount": 100, "date": None}, ensure_ascii=False)}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "out"
    rc = cli_main(["score", "--eval", str(eval_p), "--preds", f"BF16={p_bf16}", f"Q4_K_M={p_q4}", "--out", str(out_dir)])
    assert rc == 0
    for fn in ("report.json", "diffs.json", "report.md", "chart.svg"):
        assert (out_dir / fn).exists()

    diff_out = tmp_path / "diff.json"
    rc2 = cli_main(["diff", "--eval", str(eval_p), "--a", str(p_bf16), "--b", str(p_q4), "--out", str(diff_out)])
    assert rc2 == 0
    d = json.loads(diff_out.read_text(encoding="utf-8"))
    assert d["text_changed"] == 1
