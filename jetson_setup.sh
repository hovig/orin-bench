#!/usr/bin/env bash
# Build llama.cpp with CUDA on a Jetson Orin Nano (JetPack, sm_87) and print run commands.
# Check the llama.cpp build docs if a flag has changed.
set -euo pipefail

export PATH=/usr/local/cuda/bin:$PATH

echo "== Power mode (pick the highest mode listed, then re-run jetson_clocks) =="
sudo nvpmodel -q || true
sudo jetson_clocks || true

sudo apt-get update
sudo apt-get install -y build-essential cmake git curl libcurl4-openssl-dev python3

[ -d llama.cpp ] || git clone https://github.com/ggml-org/llama.cpp
cd llama.cpp
cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=87 -DLLAMA_CURL=ON
cmake --build build --config Release -j2   # -j2: the Nano has 8 GB shared RAM

cat <<'EOF'

Done. Start the server (downloads a ~3B Q4_K_M model on first run, then works offline):

  ./llama.cpp/build/bin/llama-server \
    -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M \
    -ngl 99 -c 8192 --parallel 4 --host 127.0.0.1 --port 8080

(-c is shared across --parallel slots: 8192 / 4 = 2048 tokens per request.)

In another terminal:
  tegrastats --interval 1000 --logfile tegrastats.log &
  python3 gen_data.py
  python3 bench.py --label orin-nano-online --model local
EOF
