#!/usr/bin/env python3
"""Generate SYNTHETIC oil-and-gas maintenance notes and questions. No real data."""
import argparse
import json
import random

KINDS = {
    "P": "centrifugal pump",
    "C": "gas compressor",
    "V": "separator vessel",
    "E": "heat exchanger",
    "K": "turbine",
}
FACTS = [
    ("seal bolt torque", lambda r: f"{r.randint(40, 140)} Nm",
        "What is the seal bolt torque for {tag}?"),
    ("inspection interval", lambda r: f"{r.choice([3, 6, 9, 12, 18, 24])} months",
        "How often must {tag} be inspected?"),
    ("maximum operating pressure", lambda r: f"{r.randint(20, 250)} bar",
        "What is the maximum operating pressure of {tag}?"),
    ("lubricant grade", lambda r: r.choice(["ISO VG 32", "ISO VG 46", "ISO VG 68", "ISO VG 100"]),
        "Which lubricant grade does {tag} use?"),
    ("vibration alarm limit", lambda r: f"{r.choice([4.5, 5.6, 7.1, 9.0, 11.2])} mm/s",
        "What is the vibration alarm limit for {tag}?"),
]
FILLER = [
    "Crew reported normal operation during the last shift handover.",
    "Spare parts were checked against the warehouse list and are available on site.",
    "Access to the unit requires a permit to work and gas testing before entry.",
    "The last turnaround report notes no deviations from the maintenance plan.",
    "Operators should log any abnormal noise, heat or leakage in the shift book.",
    "Remote monitoring data is synced when the satellite link is available.",
    "Calibration records for the instrumentation are stored in the site archive.",
    "The vendor manual revision applies to all units installed after the retrofit.",
    "Weather conditions can delay outdoor inspection work on this platform.",
    "Contact the area supervisor before isolating the unit for any reason.",
    "Cleaning and housekeeping must be completed before the inspection sign-off.",
    "Photographs of the nameplate are attached to the equipment record.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=150)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    r = random.Random(a.seed)
    import os
    os.makedirs(a.out, exist_ok=True)
    used = set()
    docs, qs = [], []
    while len(docs) < a.docs:
        kind = r.choice(list(KINDS))
        tag = f"{kind}-{r.randint(100, 999)}"
        fi = r.randrange(len(FACTS))
        if (tag, fi) in used:
            continue
        used.add((tag, fi))
        name, valfn, qtmpl = FACTS[fi]
        val = valfn(r)
        head = f"Record {tag} ({KINDS[kind]}): the {name} is {val}."
        body = " ".join(r.sample(FILLER, 5))
        doc_id = f"D{len(docs):04d}"
        docs.append({"id": doc_id, "text": f"{head} {body}"})
        qs.append({"q": qtmpl.format(tag=tag), "expected": val, "doc_id": doc_id})
    with open(os.path.join(a.out, "docs.jsonl"), "w") as f:
        for d in docs:
            f.write(json.dumps(d) + "\n")
    with open(os.path.join(a.out, "questions.jsonl"), "w") as f:
        for q in qs:
            f.write(json.dumps(q) + "\n")
    print(f"wrote {len(docs)} docs and {len(qs)} questions to {a.out}/")


if __name__ == "__main__":
    main()
