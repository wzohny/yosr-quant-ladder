"""Command-line interface for yosr-quant-ladder."""
from __future__ import annotations

import argparse
import json
import pathlib
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import __version__
from .diff import compare_runs
from .report import build_ladder_report, render_markdown, write_report_bundle
from .runner import run_level, run_perplexity
from .scorers import get_scorer


def _read_jsonl(path: pathlib.Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _load_preds(path: pathlib.Path) -> Dict[str, str]:
    preds: Dict[str, str] = {}
    for item in _read_jsonl(path):
        preds[str(item["id"])] = str(
            item.get("prediction")
            if "prediction" in item
            else (item.get("response") or item.get("output") or "")
        )
    return preds


def _parse_kv_specs(items: Sequence[str]) -> List[Tuple[str, pathlib.Path]]:
    out: List[Tuple[str, pathlib.Path]] = []
    for item in items:
        if "=" not in item:
            raise ValueError(f"Expected LEVEL=PATH, got {item!r}")
        k, v = item.split("=", 1)
        out.append((k.strip(), pathlib.Path(v.strip())))
    return out


def _cmd_run(args: argparse.Namespace) -> int:
    eval_rows = _read_jsonl(pathlib.Path(args.eval))
    scorer = get_scorer(args.scorer)
    models = _parse_kv_specs(args.models)
    out_dir = pathlib.Path(args.out)
    preds_dir = out_dir / "preds"
    preds_dir.mkdir(parents=True, exist_ok=True)

    sys_prompt: Optional[str] = None
    if args.system_prompt:
        sys_prompt = pathlib.Path(args.system_prompt).read_text(encoding="utf-8")

    preds_by_level: Dict[str, Dict[str, str]] = {}
    meta_by_level: Dict[str, Dict[str, Any]] = {}

    for lvl, gguf in models:
        out_p = preds_dir / f"{lvl}.jsonl"
        meta = run_level(
            gguf,
            eval_rows,
            out_p,
            system_prompt=sys_prompt,
            template=args.template,
            llama_server_bin=args.llama_server,
            threads=args.threads,
            batch_size=args.batch_size,
            parallel=args.parallel,
            ctx_size=args.ctx_size,
            max_tokens=args.max_tokens,
            n_gpu_layers=args.ngl,
            seed=args.seed,
        )
        if args.perplexity_file:
            ppl = run_perplexity(
                gguf,
                pathlib.Path(args.perplexity_file),
                llama_perplexity_bin=args.llama_perplexity,
                threads=args.threads,
                batch_size=args.batch_size,
                n_gpu_layers=args.ngl,
            )
            meta["perplexity"] = ppl.get("ppl")
            meta["perplexity_stderr"] = ppl.get("ppl_stderr")
        meta_by_level[lvl] = meta
        preds_by_level[lvl] = _load_preds(out_p)

    smoke_ids = [s.strip() for s in args.smoke_ids.split(",") if s.strip()] if args.smoke_ids else None
    bundle = build_ladder_report(
        eval_rows,
        preds_by_level,
        scorer,
        baseline_level=args.baseline,
        meta_by_level=meta_by_level,
        smoke_ids=smoke_ids,
        title=args.title,
    )
    paths = write_report_bundle(bundle, out_dir)
    print(render_markdown(bundle["summary"]))
    print("Wrote:", json.dumps(paths, indent=2))
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    eval_rows = _read_jsonl(pathlib.Path(args.eval))
    scorer = get_scorer(args.scorer)
    pred_specs = _parse_kv_specs(args.preds)
    preds_by_level = {lvl: _load_preds(p) for lvl, p in pred_specs}

    meta_by_level: Dict[str, Dict[str, Any]] = {}
    if args.meta:
        meta_by_level = json.loads(pathlib.Path(args.meta).read_text(encoding="utf-8"))

    smoke_ids = [s.strip() for s in args.smoke_ids.split(",") if s.strip()] if args.smoke_ids else None
    bundle = build_ladder_report(
        eval_rows,
        preds_by_level,
        scorer,
        baseline_level=args.baseline,
        meta_by_level=meta_by_level,
        smoke_ids=smoke_ids,
        title=args.title,
    )
    if args.out:
        paths = write_report_bundle(bundle, pathlib.Path(args.out))
        print(render_markdown(bundle["summary"]))
        print("Wrote:", json.dumps(paths, indent=2))
    else:
        print(render_markdown(bundle["summary"]))
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    eval_rows = _read_jsonl(pathlib.Path(args.eval))
    scorer = get_scorer(args.scorer)
    pa = _load_preds(pathlib.Path(args.a))
    pb = _load_preds(pathlib.Path(args.b))
    res = compare_runs(eval_rows, pa, pb, scorer)
    summary = {k: v for k, v in res.items() if k != "changed_rows"}
    print(json.dumps(summary, indent=2))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="yosr-quant-ladder",
        description="Run the same eval across GGUF quantization levels with llama.cpp and report where quality holds and where it breaks.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Run llama-server across GGUF levels, score, diff, and write reports.")
    r.add_argument("--eval", required=True, help="Path to eval JSONL.")
    r.add_argument("--models", required=True, nargs="+", help="LEVEL=PATH_TO_GGUF pairs (e.g. BF16=a.gguf Q4_K_M=b.gguf).")
    r.add_argument("--out", required=True, help="Output directory for preds and report bundle.")
    r.add_argument("--scorer", default="json-kit", help="Scorer name ('json-kit', 'exact', or 'module:callable').")
    r.add_argument("--baseline", default=None, help="Baseline level name (default: BF16 or first level).")
    r.add_argument("--system-prompt", default=None, help="Optional path to system prompt file.")
    r.add_argument("--template", default="qwen35-nothink", choices=["qwen35-nothink", "chatml", "raw"])
    r.add_argument("--llama-server", default="llama-server")
    r.add_argument("--llama-perplexity", default="llama-perplexity")
    r.add_argument("--threads", type=int, default=8)
    r.add_argument("--batch-size", type=int, default=512)
    r.add_argument("--parallel", type=int, default=4)
    r.add_argument("--ctx-size", type=int, default=8192)
    r.add_argument("--max-tokens", type=int, default=2048)
    r.add_argument("--ngl", type=int, default=99)
    r.add_argument("--seed", type=int, default=42)
    r.add_argument("--perplexity-file", default=None, help="Optional fixed text file for llama-perplexity.")
    r.add_argument("--smoke-ids", default=None, help="Optional comma-separated row IDs for smoke-test pass count.")
    r.add_argument("--title", default="Quantization Ladder Report")
    r.set_defaults(func=_cmd_run)

    s = sub.add_parser("score", help="Score and diff existing prediction JSONL files.")
    s.add_argument("--eval", required=True)
    s.add_argument("--preds", required=True, nargs="+", help="LEVEL=PATH_TO_PREDS_JSONL pairs.")
    s.add_argument("--scorer", default="json-kit")
    s.add_argument("--baseline", default=None)
    s.add_argument("--meta", default=None, help="Optional JSON file mapping level -> {size_mb, mean_gen_tok_s, perplexity}.")
    s.add_argument("--smoke-ids", default=None)
    s.add_argument("--out", default=None, help="Optional output directory for report bundle.")
    s.add_argument("--title", default="Quantization Ladder Report")
    s.set_defaults(func=_cmd_score)

    d = sub.add_parser("diff", help="Compare two prediction JSONL files row by row.")
    d.add_argument("--eval", required=True)
    d.add_argument("--a", required=True, help="Baseline predictions JSONL.")
    d.add_argument("--b", required=True, help="Candidate predictions JSONL.")
    d.add_argument("--scorer", default="json-kit")
    d.add_argument("--out", default=None, help="Optional path to write full per-row diff JSON.")
    d.set_defaults(func=_cmd_diff)

    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
