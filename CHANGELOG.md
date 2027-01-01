# Changelog

All notable changes to `yosr-quant-ladder` are documented here.

## 0.1.0 - 2027-01-01

Initial release.

- `yosr-quant-ladder run`: evaluates multiple GGUF quantization levels through `llama-server` with greedy decoding, fixed threads, batch size, and seed; optional `llama-perplexity` and smoke-test tracking.
- `yosr-quant-ladder score`: scores and diffs existing prediction JSONL files against a baseline level.
- `yosr-quant-ladder diff`: compares any two prediction runs (for run-to-run noise checks or runtime comparisons such as wllama vs native).
- Pluggable scorer interface with `yosr-json-kit` built in (`json-kit`) plus a zero-dependency `exact` scorer and `module:callable` custom scorers.
- Outputs Markdown (`report.md`), JSON (`report.json`), per-row diffs (`diffs.json`), and a standalone SVG chart (`chart.svg`).
