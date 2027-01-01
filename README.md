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

Placeholder. The Yosr JSON Extractor 0.8B reference run is still finishing. When it lands, this section will summarize `reports/0.8b/report.md`: quality, file size, speed, rows changed versus BF16, perplexity, and the 6-prompt smoke test for each level.
