## Results: Jetson Orin Nano baseline (CUDA)

**Setup:** Jetson Orin Nano (MAXN_SUPER power mode), llama.cpp built with CUDA, Llama 3.2 3B Instruct Q4_K_M, 150 synthetic maintenance notes, BM25 top-3 retrieval, about 313 input tokens and about 12 output tokens per query, 24 requests per concurrency level, one run each.

| Users | Run | TTFT p50 (s) | Per-user tok/s | Aggregate tok/s | Latency p95 (s) | Errors |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | online | 0.347 | 29.3 | 16.4 | 0.99 | 0 |
| 1 | offline | 0.080 | 29.6 | 24.4 | 0.68 | 0 |
| 2 | online | 0.127 | 24.7 | 36.6 | 0.88 | 0 |
| 2 | offline | 0.154 | 19.9 | 29.2 | 1.43 | 0 |
| 4 | online | 0.174 | 23.5 | 59.5 | 1.17 | 0 |
| 4 | offline | 0.170 | 23.3 | 59.1 | 1.18 | 0 |

Retrieval hit rate and answer accuracy were 100% in every run.

### Hardware (tegrastats, offline run)
| Metric | Value |
| --- | --- |
| Power, idle | about 7.2 W |
| Power, under load | about 18.1 W average, 19.1 W peak |
| GPU utilization under load | about 91% |
| RAM | 6.66 GB before the run, 6.85 GB peak, of 7.42 GB |
| Junction temperature | 55 C to 61 C |
| Energy per query (4 users) | about 3.8 J (about 1 Wh per 1,000 queries) |

### Reading the results
- Aggregate throughput scales with users: about 59 tok/s at 4 users, with about 23 tok/s per user and p95 latency near 1.2 s.
- Online and offline results match at 4 users (59.5 vs 59.1 tok/s). The network is not in the inference path.
- The 1- and 2-user differences between runs are run-to-run noise. The slow online 1-user TTFT looks like a cold start.
- `oc3_event_cnt` rose from 149 to 306 during the run (over-current events on one rail). Possible throttling at max power mode; not yet investigated.

### Limits
- Synthetic, templated data; facts sit at the start of each note, so accuracy is a pipeline check, not a quality claim.
- 24 requests per level, single run; answers are short (about 12 tokens).
- The 4-user ceiling is the server's `--parallel 4` setting, not the Nano's limit.
- Only about 0.6 GB of RAM is free with the model loaded.
- This is a CUDA baseline on a small edge device, not an AMD result.

### Next
- Rerun with `--requests 60` and a longer warm-up for stable numbers.
- Run the same harness against Lemonade or vLLM on ROCm (Ryzen AI Max+ PRO 128GB, Radeon AI PRO R9700), including a larger model only the 128GB box can hold.