# yosr-quant-ladder

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://pypi.org/project/yosr-quant-ladder/)

Run the same eval across GGUF quantization levels with llama.cpp and see where quality holds and where it breaks.

`yosr-quant-ladder` runs each GGUF through a local `llama-server` with greedy decoding and fixed threads, batch size, parallel slots, and seed. It scores every level with a pluggable scorer (`yosr-json-kit` is built in), then reports quality against file size and speed, plus a per-row diff against a baseline level. Changed-row counts are reported next to the averages, because a small metric shift can hide many rows that changed in both directions.

## Install

```bash
pip install yosr-quant-ladder
pip install "yosr-quant-ladder[json-kit]"   # built-in JSON scorer
```

The `run` command needs `llama-server` on your PATH (and `llama-perplexity` if you ask for perplexity). The core package has no Python dependencies.

## Usage

```bash
yosr-quant-ladder run \
  --eval heldout_eval.jsonl \
  --system-prompt system_prompt.txt \
  --models BF16=model-BF16.gguf Q8_0=model-Q8_0.gguf Q4_K_M=model-Q4_K_M.gguf \
  --baseline BF16 \
  --threads 8 --batch-size 512 --parallel 4 --seed 42 \
  --perplexity-file sample.txt \
  --smoke-ids liquidai_test_1,liquidai_test_49 \
  --out reports/ladder
```

Score prediction files you already have:

```bash
yosr-quant-ladder score --eval heldout_eval.jsonl \
  --preds BF16=preds/BF16.jsonl Q4_K_M=preds/Q4_K_M.jsonl \
  --out reports/ladder
```

Compare any two prediction files, for a repeat run or another runtime:

```bash
yosr-quant-ladder diff --eval heldout_eval.jsonl --a preds/Q4_K_M.jsonl --b preds/Q4_K_M_repeat.jsonl --out noise.json
```

## Outputs

- `report.md` and `report.json`: one row per level with size, generation tok/s, JSON valid, schema valid, exact match, field F1, rows changed vs the baseline, perplexity, and smoke-test passes.
- `diffs.json`: per-row changes vs the baseline, including field-level differences and both predictions.
- `chart.svg`: exact match, field F1, and schema validity against file size.

## Scorers

- `json-kit` (default): `yosr-json-kit`, the exact-value JSON scorer used for the Yosr JSON Extractor 0.8B model card.
- `exact`: stripped string equality against `expected` or `extraction`.
- `module.path:callable`: your own `score_row(eval_row, prediction) -> dict` with at least `exact_ok`.

## Prompt format

The default template `qwen35-nothink` builds:

```
<|im_start|>system
{system prompt}<|im_end|>
<|im_start|>user
{user message from the eval row}<|im_end|>
<|im_start|>assistant
<think>

</think>

```

`chatml` omits the empty think block. `raw` sends the row prompt unchanged.

## Reference run

`reports/0.8b/` has the Yosr JSON Extractor 0.8B ladder on the 574-row held-out eval: BF16, Q8_0, Q6_K, Q5_K_M, Q4_K_M, Q3_K_M, and Q2_K, a Q4_K_M repeat, and a wllama browser comparison. Model weights are not included.

## License

Apache-2.0

## Results

Reference run: Yosr JSON Extractor 0.8B ([YosrAI/yosr-json-extract-qwen3.5-0.8b](https://huggingface.co/YosrAI/yosr-json-extract-qwen3.5-0.8b)) on its frozen 574-row held-out eval, scored with [yosr-json-kit](https://pypi.org/project/yosr-json-kit/), llama.cpp greedy decoding on an Apple M4. Baseline is BF16.

| Level | Size (MB) | JSON valid | Schema valid | Exact match | Field F1 | Rows changed vs BF16 (semantic) | Perplexity | Smoke (6 prompts) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BF16 | 1447 | 100.00% | 99.13% | 68.47% | 94.57% | 0 | 16.29 | 6/6 |
| Q8_0 | 774 | 100.00% | 99.13% | 68.47% | 94.61% | 10 | 16.26 | 6/6 |
| Q6_K | 601 | 100.00% | 99.13% | 68.82% | 94.50% | 32 | 16.39 | 6/6 |
| Q5_K_M | 554 | 100.00% | 99.13% | 67.42% | 94.38% | 54 | 16.82 | 6/6 |
| Q4_K_M | 510 | 99.83% | 97.56% | 64.81% | 93.69% | 99 | 17.09 | 5/6 |
| Q3_K_M | 450 | 99.13% | 95.30% | 54.88% | 91.65% | 195 | 20.82 | 4/6 |
| Q2_K | 411 | 10.80% | 0.52% | 0.00% | 3.53% | 574 | 92.15 | 0/6 |

What it shows:

- Q8_0 matches BF16 at about half the size, and Q6_K is within noise (5 rows lost, 7 gained on exact match).
- Q4_K_M costs 3.7 points of exact match; Q3_K_M costs 13.6.
- JSON validity stays above 99% down to Q3_K_M, perplexity moves about 5% at Q4_K_M, and a 6-prompt smoke test stays perfect through Q5_K_M. None of them shows the drop that exact match shows.
- Repeating Q4_K_M changed 0 of 574 rows, so the differences are not run-to-run noise.

Full reports, per-slice and per-field breakdowns, and example diffs are in [`reports/0.8b/`](https://github.com/wzohny/yosr-quant-ladder/tree/main/reports/0.8b).

