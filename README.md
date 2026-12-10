# orin-bench v0.1.1
<i> Local document-assistant benchmark: Jetson Orin Nano baseline (Nvidia) &rarr; then AMD</i>

## What this proves, and what it does not
- Proves: a working local RAG pipeline, a repeatable harness, and a real **CUDA edge baseline** (latency, throughput, concurrency, accuracy, offline behavior, cost per query).
- Does not prove: anything about AMD silicon. The Orin Nano has 8GB shared memory, so it only runs ~3B-class models. 
- The same harness runs unchanged against AMD: only `--base-url` and `--model` change. 

## Scenario
Field and operations teams ask questions of proprietary maintenance and subsurface documents. Data cannot go to a public cloud, and sites may have weak connectivity. All data here is synthetic.

## KPIs (targets come from the customer, not from this kit)
| KPI | How it is measured |
| --- | --- |
| Time to first token (p50/p95) | streamed response, per concurrency level |
| Per-user decode tokens/sec | tokens after first token / time |
| Aggregate tokens/sec and queries/min | all users together |
| Concurrent users before latency breaks | levels 1, 2, 4 (edit `--concurrency`) |
| Retrieval hit rate, answer accuracy | known answer per synthetic question |
| Offline behavior | rerun with network unplugged, label `-offline` |
| Cost per query vs cloud | `--hw-cost --watts` and `--cloud-in --cloud-out` |

## Steps on the Jetson

> [> Run steps here ](docs/RUN_STEPS.md)


## Results Summary

### What the test did
Each query ran the same steps:

1. Take a question about a made-up maintenance record.
2. Find the 3 best-matching notes out of 150 (BM25 keyword search).
3. Send the question and notes to the 3B model on the Orin GPU, about 313 tokens in.
4. Stream back a roughly 12-token answer, and time it.

Ran that at 1, 2 and 4 simultaneous users, first online and then offline.

<b> Here is what happened, check summary: </b>

> [> Summary + Results doc](docs/SUMMARY.md)

## Fairness rules for the AMD run
Same model family and quantization (for the like-for-like test), same data and seed, same `--top-k` and `--max-tokens`, temperature 0, same concurrency levels. Then add a second run with a larger model that only the 128 GB box can hold.

## AMD run (proposed)
- Lemonade: `--base-url http://127.0.0.1:13305/api/v1 --model <model name from lemonade list>`
- vLLM on ROCm: `--base-url http://127.0.0.1:8000/v1`
- Compare Ryzen AI Max+ PRO 128GB (large models, capacity per dollar) against Radeon AI PRO R9700 (concurrency, throughput).

## Self-test without a model
```
python3 gen_data.py
python3 mock_server.py 8099 &
python3 bench.py --base-url http://127.0.0.1:8099/v1 --label selftest
```
