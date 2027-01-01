# Yosr JSON Extractor 0.8B quantization ladder (574 rows)

- **Eval rows:** 574
- **Baseline:** `BF16`
- **Scorer:** `json-kit`

## Quality vs. Size vs. Speed

| Level | Size (MB) | Gen tok/s | JSON Valid | Schema Valid | Exact Match | Field F1 | Changed vs Baseline | Exact (-/+) | Perplexity | Smoke (exact) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BF16 | 1446.5 | 27.5 | 100.00% | 99.13% | 68.47% | 94.57% | 0 (0 sem) | -0 / +0 | 16.288 | 6/6 |
| Q8_0 | 774.2 | 36.5 | 100.00% | 99.13% | 68.47% | 94.61% | 12 (10 sem) | -0 / +0 | 16.256 | 6/6 |
| Q6_K | 600.6 | 34.2 | 100.00% | 99.13% | 68.82% | 94.50% | 36 (32 sem) | -5 / +7 | 16.386 | 6/6 |
| Q5_K_M | 553.9 | 32.0 | 100.00% | 99.13% | 67.42% | 94.38% | 63 (54 sem) | -15 / +9 | 16.816 | 6/6 |
| Q4_K_M | 509.9 | 37.7 | 99.83% | 97.56% | 64.81% | 93.69% | 127 (99 sem) | -34 / +13 | 17.085 | 5/6 |
| Q3_K_M | 449.9 | 38.2 | 99.13% | 95.30% | 54.88% | 91.65% | 214 (195 sem) | -91 / +13 | 20.816 | 4/6 |
| Q2_K | 411.2 | 58.5 | 10.80% | 0.52% | 0.00% | 3.53% | 574 (574 sem) | -393 / +0 | 92.145 | 0/6 |

## Repeatability / Noise Check

- **Level repeated:** `Q4_K_M`
- **Rows with text change run-to-run:** 0 / 574
- **Rows with semantic change:** 0

## Extra Comparisons

- **Modal BF16 LoRA vs GGUF BF16:** 11 text-changed rows (8 semantic), exact -1 / +2.
- **Published Q4_K_M vs rebuilt Q4_K_M:** 14 text-changed rows (11 semantic), exact -4 / +3.
- **Published Q8_0 vs rebuilt Q8_0:** 0 text-changed rows (0 semantic), exact -0 / +0.
- **wllama Q4_K_M vs native Q4_K_M:** 42 text-changed rows (37 semantic), exact -6 / +5.
