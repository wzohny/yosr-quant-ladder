# Essay breakdown: Yosr JSON Extractor 0.8B quant ladder

## Smoke test (exact match) per row

| Row | BF16 | Q8_0 | Q6_K | Q5_K_M | Q4_K_M | Q3_K_M | Q2_K |
|---|---|---|---|---|---|---|---|
| liquidai_test_1 | pass | pass | pass | pass | pass | pass | fail |
| liquidai_test_49 | pass | pass | pass | pass | pass | pass | fail |
| syn_00591 | pass | pass | pass | pass | schema | schema | fail |
| syn_01179 | pass | pass | pass | pass | pass | pass | fail |
| syn_00205 | pass | pass | pass | pass | pass | pass | fail |
| syn_00723 | pass | pass | pass | pass | pass | schema | fail |

pass = exact match; schema = schema-valid but not exact; fail = not schema-valid.

## Slices (exact match / field F1)

| Slice | BF16 | Q8_0 | Q6_K | Q5_K_M | Q4_K_M | Q3_K_M | Q2_K |
|---|---|---|---|---|---|---|---|
| overall | 68.5% / 94.6% (n=574) | 68.5% / 94.6% (n=574) | 68.8% / 94.5% (n=574) | 67.4% / 94.4% (n=574) | 64.8% / 93.7% (n=574) | 54.9% / 91.6% (n=574) | 0.0% / 3.5% (n=574) |
| liquidai_en | 78.4% / 97.5% (n=402) | 78.4% / 97.5% (n=402) | 79.3% / 97.6% (n=402) | 76.4% / 97.4% (n=402) | 73.6% / 96.9% (n=402) | 62.2% / 94.9% (n=402) | 0.0% / 5.1% (n=402) |
| liquidai_ar | 63.4% / 93.6% (n=41) | 63.4% / 93.6% (n=41) | 65.8% / 93.1% (n=41) | 65.8% / 93.8% (n=41) | 58.5% / 93.6% (n=41) | 51.2% / 89.9% (n=41) | 0.0% / 2.0% (n=41) |
| synthetic_ar | 42.9% / 90.8% (n=70) | 42.9% / 91.0% (n=70) | 40.0% / 90.3% (n=70) | 41.4% / 91.0% (n=70) | 41.4% / 90.4% (n=70) | 38.6% / 87.5% (n=70) | 0.0% / 0.5% (n=70) |
| synthetic_mixed | 26.5% / 85.6% (n=34) | 26.5% / 85.4% (n=34) | 26.5% / 85.6% (n=34) | 35.3% / 85.3% (n=34) | 32.4% / 85.3% (n=34) | 23.5% / 82.6% (n=34) | 0.0% / 0.0% (n=34) |
| synthetic_en | 48.1% / 89.8% (n=27) | 48.1% / 89.8% (n=27) | 44.4% / 89.3% (n=27) | 44.4% / 88.0% (n=27) | 44.4% / 83.7% (n=27) | 33.3% / 86.1% (n=27) | 0.0% / 1.5% (n=27) |
| schemacast_shapes | 36.4% / 86.6% (n=55) | 36.4% / 86.8% (n=55) | 32.7% / 86.3% (n=55) | 32.7% / 85.5% (n=55) | 30.9% / 83.3% (n=55) | 30.9% / 82.9% (n=55) | 0.0% / 0.3% (n=55) |
| injection_traps | 35.3% / 90.4% (n=17) | 35.3% / 90.4% (n=17) | 29.4% / 88.8% (n=17) | 41.2% / 90.4% (n=17) | 35.3% / 87.6% (n=17) | 23.5% / 87.8% (n=17) | 0.0% / 3.0% (n=17) |

## Field breakage vs BF16 (semantic changes)

### Q8_0

- Semantic changed rows: 10 (text changed 12)
- Exact regressed / improved: 0 / 0
- By value type: {"string": 21, "date": 7, "number": 1}
- By language: {"en": 4, "ar": 4, "mixed": 2}
- By slice: {"overall": 10, "liquidai_en": 1, "synthetic_ar": 4, "synthetic_en": 3, "schemacast_shapes": 5, "synthetic_mixed": 2}
- Top fields: flows[].target (8), flows[].source (8), action_items[].due_date (3), tasks[].due_date (2), plan (1), service_name (1), meeting_date (1), next_meeting_date (1), funnel_name (1), reference_id (1), line_items[].quantity (1), line_items[].description (1)

### Q6_K

- Semantic changed rows: 32 (text changed 36)
- Exact regressed / improved: 5 / 7
- By value type: {"string": 44, "number": 3, "date": 15, "null": 1}
- By language: {"ar": 14, "en": 16, "mixed": 2}
- By slice: {"overall": 32, "liquidai_ar": 6, "liquidai_en": 12, "synthetic_ar": 8, "injection_traps": 3, "schemacast_shapes": 6, "synthetic_en": 4, "synthetic_mixed": 2}
- Top fields: special_clauses[] (6), flows[].target (5), tasks[].due_date (4), service_name (3), line_items[].description (3), action_items[].due_date (3), trend[].period (3), flows[].source (3), attachments[] (3), carrier (1), status (1), assigned_to (1)

### Q5_K_M

- Semantic changed rows: 54 (text changed 63)
- Exact regressed / improved: 15 / 9
- By value type: {"string": 79, "null": 4, "date": 11, "number": 17}
- By language: {"en": 31, "ar": 13, "mixed": 10}
- By slice: {"overall": 54, "liquidai_en": 24, "liquidai_ar": 3, "synthetic_en": 7, "synthetic_ar": 10, "synthetic_mixed": 10, "injection_traps": 2, "schemacast_shapes": 14}
- Top fields: flows[].source (16), flows[].target (14), trend[].revenue_sar (5), special_clauses[] (4), line_items[].description (4), records[].date (4), items[].value (4), extras[].price (3), trend[].period (3), funnel_name (3), service_name (2), other_parties[].name (2)

### Q4_K_M

- Semantic changed rows: 99 (text changed 127)
- Exact regressed / improved: 34 / 13
- By value type: {"string": 123, "number": 30, "null": 3, "date": 41, "array": 3, "boolean": 1, "unparsed_or_structure": 1}
- By language: {"en": 58, "ar": 27, "mixed": 14}
- By slice: {"overall": 99, "liquidai_en": 49, "liquidai_ar": 8, "synthetic_ar": 19, "synthetic_en": 9, "synthetic_mixed": 14, "schemacast_shapes": 23, "injection_traps": 7}
- Top fields: records[].date (14), flows[].target (14), flows[].source (11), records[].revenue_sar (6), service_name (5), records[].month (5), board_name (5), location (4), agent_name (4), other_parties[].vehicle_plate (4), action_items[].due_date (4), records[].active_users (4)

### Q3_K_M

- Semantic changed rows: 195 (text changed 214)
- Exact regressed / improved: 91 / 13
- By value type: {"string": 267, "null": 15, "number": 60, "date": 100, "unparsed_or_structure": 5, "array": 5, "boolean": 1}
- By language: {"en": 126, "ar": 49, "mixed": 20}
- By slice: {"overall": 195, "liquidai_en": 113, "liquidai_ar": 17, "synthetic_ar": 32, "injection_traps": 7, "synthetic_en": 13, "synthetic_mixed": 20, "schemacast_shapes": 30}
- Top fields: flows[].source (36), flows[].target (32), vaccinations[].date_given (15), vaccinations[].next_due_date (14), flows[].value (14), other_parties[].vehicle_plate (12), line_items[].description (12), action_items[].due_date (10), tasks[].due_date (10), records[].date (8), veterinarian (7), other_parties[].insurer (6)

### Q2_K

- Semantic changed rows: 574 (text changed 574)
- Exact regressed / improved: 393 / 0
- By value type: {"date": 109, "string": 308, "unparsed_or_structure": 512, "number": 116, "boolean": 17, "null": 24}
- By language: {"en": 429, "ar": 111, "mixed": 34}
- By slice: {"overall": 574, "liquidai_en": 402, "liquidai_ar": 41, "synthetic_ar": 70, "injection_traps": 17, "schemacast_shapes": 55, "synthetic_en": 27, "synthetic_mixed": 34}
- Top fields: <unparsed or non-json> (512), currency (35), end_date (14), start_date (14), location (11), tuition_fee (10), schedule (9), records[].date (8), records[].defect_rate_pct (8), records[].revenue_sar (8), event_date (7), dress_code (6)

## Example rows

### liquidai_test_108 at Q4_K_M (en)

- arrival_airport: BF16 "CNS" -> "BNE"

### liquidai_test_110 at Q4_K_M (en)

- issuing_authority: BF16 null -> "Ravondale Civil Works Pty Ltd"

### liquidai_test_115 at Q4_K_M (en)

- response_deadline: BF16 "2023-05-05" -> "2023-05-11"

