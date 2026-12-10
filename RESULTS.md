## What the numbers say

```json
python3 bench.py --label orin-nano-online --model local

[orin-nano-online] warm-up...
{"concurrency": 1, "requests": 24, "errors": 0, "wall_s": 18.11, "ttft_p50_s": 0.347, "ttft_p95_s": 0.358, "lat_p50_s": 0.805, "lat_p95_s": 0.985, "user_decode_tps": 29.26, "agg_tps": 16.4, "queries_per_min": 79.51, "retrieval_hit": 1.0, "accuracy": 1.0, "avg_in_tokens": 312.8, "avg_out_tokens": 12.4}
{"concurrency": 2, "requests": 24, "errors": 0, "wall_s": 8.1, "ttft_p50_s": 0.127, "ttft_p95_s": 0.164, "lat_p50_s": 0.741, "lat_p95_s": 0.881, "user_decode_tps": 24.7, "agg_tps": 36.64, "queries_per_min": 177.67, "retrieval_hit": 1.0, "accuracy": 1.0, "avg_in_tokens": 312.8, "avg_out_tokens": 12.4}
{"concurrency": 4, "requests": 24, "errors": 0, "wall_s": 4.99, "ttft_p50_s": 0.174, "ttft_p95_s": 0.281, "lat_p50_s": 0.782, "lat_p95_s": 1.167, "user_decode_tps": 23.52, "agg_tps": 59.53, "queries_per_min": 288.64, "retrieval_hit": 1.0, "accuracy": 1.0, "avg_in_tokens": 312.8, "avg_out_tokens": 12.4}

saved results/orin-nano-online-20261210-140238.json and results/orin-nano-online-20261210-140238.csv
concurrency | ttft p50/p95 (s) | user tok/s | agg tok/s | hit | acc | errors
          1 |  0.347/0.358  |      29.26 |      16.4 | 1.0 | 1.0 | 0
          2 |  0.127/0.164  |       24.7 |     36.64 | 1.0 | 1.0 | 0
          4 |  0.174/0.281  |      23.52 |     59.53 | 1.0 | 1.0 | 0
```

- Throughput scales. Aggregate output goes 16 → 37 → 60 tok/s from 1 to 4 users, while per-user speed only drops from 29 to 24 tok/s. The 3B model on the Orin batches well.
- Latency holds at 4 users. The p95 total latency stays around 1.2 s.
- The c=1 TTFT (0.347 s) is probably inflated. It's higher than c=2 and c=4, which points to a cold GPU and cache from the short warm-up, not a real effect. Don't quote it until it's rerun.
- The accuracy score is easy mode. The synthetic facts are templated and sit at the start of each document. Describe it as a pipeline check, not a quality claim.
- The answers are short (about 12 tokens), so the tok/s figures are a bit noisy.
- This stops at 4 users because the server has 4 slots. It isn't the Nano's limit.

