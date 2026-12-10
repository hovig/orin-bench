# orin-bench v0.1.0
<i> Local document-assistant benchmark: Jetson Orin Nano baseline (Nvidia) &rarr; then AMD</i>

## What this proves, and what it does not
- Proves: a working local RAG pipeline, a repeatable harness, and a real **CUDA edge baseline** (latency, throughput, concurrency, accuracy, offline behavior, cost per query).
- Does not prove: anything about AMD silicon. The Orin Nano has 8 GB shared memory, so it only runs ~3B-class models. Say this plainly.
- The same harness runs unchanged against AMD: only `--base-url` and `--model` change. That is the point of the AMD proposal.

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
1. `bash jetson_setup.sh` (builds llama.cpp with CUDA, prints the server command).
2. Start `llama-server` (command printed by the script).
3. `python3 gen_data.py`
4. `tegrastats --interval 1000 --logfile tegrastats.log &` then:
   `python3 bench.py --label orin-nano-online --model local --hw-cost <price> --watts <avg from tegrastats> --cloud-in <usd/1M> --cloud-out <usd/1M>`
5. Unplug the network, run the same command with `--label orin-nano-offline`.
6. Record: model name and quantization, power mode, ambient notes, peak memory from tegrastats.

## Fairness rules for the AMD run
Same model family and quantization (for the like-for-like test), same data and seed, same `--top-k` and `--max-tokens`, temperature 0, same concurrency levels. Then add a second run with a larger model that only the 128 GB box can hold.

## AMD run (when you have access)
- Lemonade: `--base-url http://127.0.0.1:13305/api/v1 --model <model name from lemonade list>`
- vLLM on ROCm: `--base-url http://127.0.0.1:8000/v1`
- Compare Ryzen AI Max+ PRO 128GB (large models, capacity per dollar) against Radeon AI PRO R9700 (concurrency, throughput).

## Self-test without a model
```
python3 gen_data.py
python3 mock_server.py 8099 &
python3 bench.py --base-url http://127.0.0.1:8099/v1 --label selftest
```
