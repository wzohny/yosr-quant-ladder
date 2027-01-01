"""Deterministic llama.cpp runner (llama-server + llama-perplexity)."""
from __future__ import annotations

import concurrent.futures
import json
import pathlib
import re
import socket
import subprocess
import tempfile
import time
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Sequence

PPL_RE = re.compile(r"Final estimate:\s*PPL\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*(?:\+/-\s*([0-9]+(?:\.[0-9]+)?))?")


def format_prompt(
    eval_row: Mapping[str, Any],
    *,
    system_prompt: Optional[str] = None,
    template: str = "qwen35-nothink",
) -> str:
    """Format an eval row into the exact raw prompt string sent to llama-server."""
    if template == "raw":
        if "prompt" in eval_row:
            return str(eval_row["prompt"])
        msgs = eval_row.get("messages") or []
        if len(msgs) >= 2:
            return str(msgs[1]["content"])
        raise ValueError("Row needs 'prompt' or 'messages' for template='raw'")

    msgs = eval_row.get("messages") or []
    sys_text = system_prompt
    if sys_text is None:
        if msgs and msgs[0].get("role") == "system":
            sys_text = str(msgs[0]["content"])
        else:
            sys_text = ""

    if len(msgs) >= 2 and msgs[1].get("role") == "user":
        user_text = str(msgs[1]["content"])
    elif "schema" in eval_row and "document" in eval_row:
        schema_str = json.dumps(eval_row["schema"], ensure_ascii=False, separators=(",", ":"))
        user_text = f"Schema: {schema_str}\n\nDocument:\n{eval_row['document']}"
    elif "prompt" in eval_row:
        user_text = str(eval_row["prompt"])
    else:
        raise ValueError(f"Cannot build user prompt for row {eval_row.get('id')!r}")

    if template == "qwen35-nothink":
        return (
            f"<|im_start|>system\n{sys_text.strip()}<|im_end|>\n"
            f"<|im_start|>user\n{user_text.strip()}<|im_end|>\n"
            f"<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
    if template == "chatml":
        return (
            f"<|im_start|>system\n{sys_text.strip()}<|im_end|>\n"
            f"<|im_start|>user\n{user_text.strip()}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )
    raise ValueError(f"Unknown prompt template: {template!r}")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_ready(base_url: str, proc: subprocess.Popen, stderr_fh, timeout_s: float = 120.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if proc.poll() is not None:
            stderr_fh.flush()
            stderr_fh.seek(0)
            err = stderr_fh.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"llama-server exited early (code {proc.returncode}): {err[-1000:]}")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=2.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise TimeoutError(f"llama-server did not become ready within {timeout_s}s")


def _complete_one(
    base_url: str,
    row_id: str,
    prompt: str,
    *,
    max_tokens: int,
    seed: int,
    stop: Sequence[str],
    timeout_s: float = 300.0,
) -> Dict[str, Any]:
    payload = {
        "prompt": prompt,
        "n_predict": max_tokens,
        "temperature": 0.0,
        "top_k": 1,
        "top_p": 1.0,
        "repeat_penalty": 1.0,
        "seed": seed,
        "stop": list(stop),
        "cache_prompt": False,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/completion",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    wall_s = round(time.time() - t0, 4)
    timings = body.get("timings") or {}
    return {
        "id": row_id,
        "prediction": body.get("content", ""),
        "tokens_predicted": body.get("tokens_predicted", timings.get("predicted_n", 0)),
        "tokens_evaluated": body.get("tokens_evaluated", timings.get("prompt_n", 0)),
        "predicted_per_second": timings.get("predicted_per_second"),
        "prompt_per_second": timings.get("prompt_per_second"),
        "wall_s": wall_s,
    }


def run_level(
    gguf_path: pathlib.Path,
    eval_rows: Sequence[Mapping[str, Any]],
    out_preds_path: pathlib.Path,
    *,
    system_prompt: Optional[str] = None,
    template: str = "qwen35-nothink",
    llama_server_bin: str = "llama-server",
    threads: int = 8,
    batch_size: int = 512,
    parallel: int = 4,
    ctx_size: int = 8192,
    max_tokens: int = 2048,
    n_gpu_layers: int = 99,
    seed: int = 42,
    stop: Sequence[str] = ("<|im_end|>",),
    progress_every: int = 50,
) -> Dict[str, Any]:
    """Run all eval_rows against one GGUF file using llama-server."""
    gguf_path = pathlib.Path(gguf_path)
    out_preds_path = pathlib.Path(out_preds_path)
    out_preds_path.parent.mkdir(parents=True, exist_ok=True)

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    total_ctx = ctx_size * max(1, parallel)
    cmd = [
        llama_server_bin,
        "-m", str(gguf_path),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-t", str(threads),
        "-b", str(batch_size),
        "-np", str(parallel),
        "-c", str(total_ctx),
        "-ngl", str(n_gpu_layers),
        "--seed", str(seed),
        "--temp", "0",
        "--no-warmup",
    ]
    stderr_fh = tempfile.TemporaryFile()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=stderr_fh,
    )
    t_start = time.time()
    results_by_id: Dict[str, Dict[str, Any]] = {}
    try:
        _wait_ready(base_url, proc, stderr_fh)
        prompts = [
            (str(r["id"]), format_prompt(r, system_prompt=system_prompt, template=template))
            for r in eval_rows
        ]
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
            futs = {
                pool.submit(
                    _complete_one,
                    base_url,
                    rid,
                    prompt,
                    max_tokens=max_tokens,
                    seed=seed,
                    stop=stop,
                ): rid
                for rid, prompt in prompts
            }
            for fut in concurrent.futures.as_completed(futs):
                item = fut.result()
                results_by_id[item["id"]] = item
                done += 1
                if progress_every and (done % progress_every == 0 or done == len(prompts)):
                    elapsed = time.time() - t_start
                    print(
                        f"[{gguf_path.name}] {done}/{len(prompts)} rows ({elapsed:.1f}s)",
                        flush=True,
                    )
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        stderr_fh.close()

    ordered: List[Dict[str, Any]] = [results_by_id[str(r["id"])] for r in eval_rows]
    with out_preds_path.open("w", encoding="utf-8") as fh:
        for item in ordered:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    wall_total = round(time.time() - t_start, 2)
    gen_speeds = [x["predicted_per_second"] for x in ordered if x.get("predicted_per_second")]
    prompt_speeds = [x["prompt_per_second"] for x in ordered if x.get("prompt_per_second")]
    total_gen_toks = sum(int(x.get("tokens_predicted") or 0) for x in ordered)
    return {
        "gguf_file": gguf_path.name,
        "size_bytes": gguf_path.stat().st_size,
        "size_mb": round(gguf_path.stat().st_size / (1024 * 1024), 1),
        "rows": len(ordered),
        "wall_s": wall_total,
        "total_gen_tokens": total_gen_toks,
        "mean_gen_tok_s": round(sum(gen_speeds) / len(gen_speeds), 1) if gen_speeds else None,
        "mean_prompt_tok_s": round(sum(prompt_speeds) / len(prompt_speeds), 1) if prompt_speeds else None,
        "throughput_tok_s": round(total_gen_toks / wall_total, 1) if wall_total > 0 else None,
        "preds_path": str(out_preds_path),
    }


def run_perplexity(
    gguf_path: pathlib.Path,
    text_path: pathlib.Path,
    *,
    llama_perplexity_bin: str = "llama-perplexity",
    threads: int = 8,
    batch_size: int = 512,
    ctx_size: int = 512,
    n_gpu_layers: int = 99,
    chunks: int = 16,
) -> Dict[str, Any]:
    """Run llama-perplexity on a fixed text sample and parse Final estimate."""
    cmd = [
        llama_perplexity_bin,
        "-m", str(gguf_path),
        "-f", str(text_path),
        "-t", str(threads),
        "-b", str(batch_size),
        "-c", str(ctx_size),
        "-ngl", str(n_gpu_layers),
        "--chunks", str(chunks),
        "--no-warmup",
    ]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    combined = (p.stdout or "") + "\n" + (p.stderr or "")
    m = PPL_RE.search(combined)
    return {
        "exit_code": p.returncode,
        "wall_s": round(time.time() - t0, 2),
        "ppl": float(m.group(1)) if m else None,
        "ppl_stderr": float(m.group(2)) if (m and m.group(2)) else None,
    }
