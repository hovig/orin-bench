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
> <u><b>Before running, check manually for CUDA installations:</b></u>:

```bash
hostname -I
whoami
ssh <username>@<jetson-ip-address>
ls /usr/local | grep -i cuda
dpkg -l | grep -i cuda | head

# Check for the runtime packages `nvidia-l4t-cuda*` and `cuda-*` are installed. There's no toolkit, so no nvcc and no /usr/local/cuda. That confirms an issue:

apt-cache search cuda-toolkit
apt-cache policy nvidia-jetpack

# Then install whichever exists. Likely candidates on JetPack 7 are cuda-toolkit-13-0 or the nvidia-jetpack metapackage:

sudo apt-get install -y cuda-toolkit-13-0   # use the exact name from the search
# or
sudo apt-get install -y nvidia-jetpack

df -h /
ls /usr/local | grep -i cuda
/usr/local/cuda/bin/nvcc --version
ps -fp 20354
# When that returns nothing, it's done.
```

1. `bash jetson_setup.sh` (builds llama.cpp with CUDA, prints the server command).

```bash
# or build directly:
export PATH=/usr/local/cuda/bin:$PATH
cd llama.cpp            # the folder the script already cloned
rm -rf build
cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=87
cmake --build build --config Release -j2

# The -j2 is deliberate. The Nano has 8GB shared RAM + 256GB added, and more parallel jobs can run out of memory. The build takes a while.
# When it finishes, check that it worked:

ls build/bin/llama-server

# Then start the server:
./build/bin/llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M -ngl 99 -c 8192 --parallel 4 --host 127.0.0.1 --port 8080

# if errors, run:
mkdir -p ~/models && cd ~/models
curl -L -C - -o Llama-3.2-3B-Instruct-Q4_K_M.gguf \
  https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf
ls -lh Llama-3.2-3B-Instruct-Q4_K_M.gguf
./build/bin/llama-server -m ~/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf -ngl 99 -c 8192 --parallel 4 --host 127.0.0.1 --port 8080

# On a second terminal:
curl -s http://127.0.0.1:8080/v1/models

cd <path to>/llama.cpp
./build/bin/llama-server -m ~/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf -ngl 99 -c 8192 --parallel 4 --host 127.0.0.1 --port 8080
find ~ -maxdepth 3 -name llama-server -path '*build/bin*' 2>/dev/null
<full path>/llama-server -m ~/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf -ngl 99 -c 8192 --parallel 4 --host 127.0.0.1 --port 8080
curl -s http://127.0.0.1:8080/v1/models

cd <path to>/orin-bench
python3 gen_data.py
tegrastats --interval 1000 --logfile tegrastats.log &
python3 bench.py --label orin-nano-online --model local
```

2. Start `llama-server` (command printed by the script).
3. `python3 gen_data.py`
4. `tegrastats --interval 1000 --logfile tegrastats.log &` then:
   `python3 bench.py --label orin-nano-online --model local --hw-cost <price> --watts <avg from tegrastats> --cloud-in <usd/1M> --cloud-out <usd/1M>`
5. Unplug the network, run the same command with `--label orin-nano-offline`.
6. Record: model name and quantization, power mode, ambient notes, peak memory from tegrastats.

Check [Results Page](/RESULTS.md)

Next, capture power and run offline. The current tegrastats.log includes idle time, so start a fresh one for the offline run:

```bash
kill %1
tegrastats --interval 1000 --logfile tegrastats-offline.log &
```

Unplug the network (Ethernet out, Wi-Fi off), keep the server running, then:

```bash
python3 bench.py --label orin-nano-offline --model local
kill %1
```

Plug the network back in. Then get power and peak memory:

```bash
grep -o 'VDD_IN [0-9]*mW' tegrastats-offline.log | awk '{s+=$2;n++;if($2>m)m=$2} END{printf "avg %.1f W, max %.1f W\n", s/n/1000, m/1000}'
grep -o 'RAM [0-9]*/' tegrastats-offline.log | tr -dc '0-9\n' | sort -n | tail -1
```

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
