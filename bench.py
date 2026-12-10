#!/usr/bin/env python3
"""
Local RAG benchmark against any OpenAI-compatible endpoint (stdlib only).

Works unchanged against:
    llama-server on Jetson (CUDA):   --base-url http://127.0.0.1:8080/v1
    Lemonade on Ryzen AI / Radeon:   --base-url http://127.0.0.1:13305/api/v1
    vLLM on ROCm:                    --base-url http://127.0.0.1:8000/v1

Measures per concurrency level: TTFT p50/p95, latency p50/p95, per-user decode
tok/s, aggregate tok/s, retrieval hit rate, answer accuracy, errors. Optional
cost per query vs a cloud baseline.
"""
import argparse
import csv
import json
import math
import os
import platform
import re
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-\.]*")


def tok(s):
    return [t.rstrip(".") for t in TOKEN_RE.findall(s.lower())]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.toks = [tok(d["text"]) for d in docs]
        self.avg = sum(len(t) for t in self.toks) / len(self.toks)
        self.df = {}
        for t in self.toks:
            for w in set(t):
                self.df[w] = self.df.get(w, 0) + 1
        self.n = len(docs)

    def top(self, query, k=3):
        q = tok(query)
        scores = []
        for i, t in enumerate(self.toks):
            tf = {}
            for w in t:
                tf[w] = tf.get(w, 0) + 1
            s = 0.0
            for w in q:
                if w not in tf:
                    continue
                idf = math.log(1 + (self.n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                f = tf[w]
                s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(t) / self.avg))
            scores.append((s, i))
        scores.sort(reverse=True)
        return [self.docs[i] for _, i in scores[:k]]


def load_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def build_messages(question, ctx_docs):
    ctx = "\n".join(f"[{i + 1}] {d['text']}" for i, d in enumerate(ctx_docs))
    return [
        {"role": "system", "content": "Answer using only the context. Reply in one short sentence."},
        {"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"},
    ]


def stream_chat(base, model, key, messages, max_tokens, timeout):
    body = json.dumps({
        "model": model, "messages": messages, "max_tokens": max_tokens,
        "temperature": 0, "stream": True,
        "stream_options": {"include_usage": True},
    }).encode()
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    t0 = time.perf_counter()
    ttft, chunks, parts, usage = None, 0, [], None
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "ignore").strip()
            if not line.startswith("data:"):
                continue
            d = line[5:].strip()
            if d == "[DONE]":
                break
            obj = json.loads(d)
            if obj.get("usage"):
                usage = obj["usage"]
            for ch in obj.get("choices", []):
                c = (ch.get("delta") or {}).get("content")
                if c:
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    chunks += 1
                    parts.append(c)
    total = time.perf_counter() - t0
    out_tok = (usage or {}).get("completion_tokens") or chunks
    in_tok = (usage or {}).get("prompt_tokens") or 0
    return {"ttft": ttft if ttft is not None else total, "total": total,
            "out_tokens": out_tok, "in_tokens": in_tok, "text": "".join(parts)}


def pct(xs, p):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    i = min(len(xs) - 1, max(0, math.ceil(p / 100 * len(xs)) - 1))
    return xs[i]


def run_level(args, bm25, questions, conc, n):
    jobs = []
    for i in range(n):
        q = questions[i % len(questions)]
        top = bm25.top(q["q"], args.top_k)
        jobs.append((q, top, build_messages(q["q"], top)))

    def one(job):
        q, top, msgs = job
        try:
            res = stream_chat(args.base_url, args.model, args.api_key, msgs, args.max_tokens, args.timeout)
            res["ok"] = True
        except Exception as e:  # noqa: BLE001
            res = {"ok": False, "err": str(e), "ttft": 0, "total": 0, "out_tokens": 0, "in_tokens": 0, "text": ""}
        res["hit"] = any(d["id"] == q["doc_id"] for d in top)
        res["correct"] = q["expected"].lower() in res["text"].lower()
        return res

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=conc) as ex:
        results = list(ex.map(one, jobs))
    wall = time.perf_counter() - t0
    ok = [r for r in results if r["ok"]]
    dec = [r["out_tokens"] / (r["total"] - r["ttft"]) for r in ok
           if r["total"] - r["ttft"] > 1e-6 and r["out_tokens"] > 1]
    row = {
        "concurrency": conc, "requests": n, "errors": n - len(ok), "wall_s": round(wall, 2),
        "ttft_p50_s": round(pct([r["ttft"] for r in ok], 50), 3),
        "ttft_p95_s": round(pct([r["ttft"] for r in ok], 95), 3),
        "lat_p50_s": round(pct([r["total"] for r in ok], 50), 3),
        "lat_p95_s": round(pct([r["total"] for r in ok], 95), 3),
        "user_decode_tps": round(statistics.mean(dec), 2) if dec else 0.0,
        "agg_tps": round(sum(r["out_tokens"] for r in ok) / wall, 2),
        "queries_per_min": round(len(ok) / wall * 60, 2),
        "retrieval_hit": round(sum(r["hit"] for r in results) / n, 3),
        "accuracy": round(sum(r["correct"] for r in ok) / max(1, len(ok)), 3),
        "avg_in_tokens": round(statistics.mean([r["in_tokens"] for r in ok]), 1) if ok else 0,
        "avg_out_tokens": round(statistics.mean([r["out_tokens"] for r in ok]), 1) if ok else 0,
    }
    errs = [r["err"] for r in results if not r["ok"]]
    if errs:
        row["first_error"] = errs[0][:200]
    return row


def cost_report(args, row):
    out = {}
    qph = row["queries_per_min"] * 60
    if args.hw_cost and args.watts and qph > 0:
        hourly = args.hw_cost / (args.years * 8760 * args.util) + args.watts / 1000 * args.kwh_price
        out["local_usd_per_query"] = hourly / qph
    if args.cloud_in is not None and args.cloud_out is not None:
        out["cloud_usd_per_query"] = (row["avg_in_tokens"] * args.cloud_in
                                      + row["avg_out_tokens"] * args.cloud_out) / 1e6
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="local")
    ap.add_argument("--api-key", default="local")
    ap.add_argument("--data", default="data")
    ap.add_argument("--label", default="run", help="e.g. orin-nano-online, orin-nano-offline, ryzen-max-pro")
    ap.add_argument("--concurrency", default="1,2,4")
    ap.add_argument("--requests", type=int, default=24, help="requests per level (min 2x concurrency)")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--hw-cost", type=float, default=0, help="hardware price in USD")
    ap.add_argument("--watts", type=float, default=0, help="average power draw under load")
    ap.add_argument("--years", type=float, default=3)
    ap.add_argument("--util", type=float, default=0.3, help="fraction of hours the box is busy")
    ap.add_argument("--kwh-price", type=float, default=0.12)
    ap.add_argument("--cloud-in", type=float, default=None, help="USD per 1M input tokens")
    ap.add_argument("--cloud-out", type=float, default=None, help="USD per 1M output tokens")
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    docs = load_jsonl(os.path.join(args.data, "docs.jsonl"))
    questions = load_jsonl(os.path.join(args.data, "questions.jsonl"))
    bm25 = BM25(docs)

    print(f"[{args.label}] warm-up...")
    run_level(args, bm25, questions, 1, 2)

    rows = []
    for c in [int(x) for x in args.concurrency.split(",")]:
        n = max(args.requests, 2 * c)
        row = run_level(args, bm25, questions, c, n)
        row.update(cost_report(args, row))
        rows.append(row)
        print(json.dumps(row))

    os.makedirs(args.out, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = os.path.join(args.out, f"{args.label}-{stamp}")
    meta = {"label": args.label, "model": args.model, "base_url": args.base_url,
            "time": stamp, "host": platform.node(), "machine": platform.machine(),
            "docs": len(docs), "top_k": args.top_k, "max_tokens": args.max_tokens}
    with open(base + ".json", "w") as f:
        json.dump({"meta": meta, "rows": rows}, f, indent=2)
    keys = sorted({k for r in rows for k in r})
    with open(base + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"\nsaved {base}.json and {base}.csv")
    print("concurrency | ttft p50/p95 (s) | user tok/s | agg tok/s | hit | acc | errors")
    for r in rows:
        print(f"{r['concurrency']:>11} | {r['ttft_p50_s']:>6}/{r['ttft_p95_s']:<6} | "
            f"{r['user_decode_tps']:>10} | {r['agg_tps']:>9} | {r['retrieval_hit']:>3} | "
            f"{r['accuracy']:>3} | {r['errors']}")


if __name__ == "__main__":
    main()
