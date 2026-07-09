"""
Generate per-annotator batch JSON files for the annotation tool.

Assignment strategy:
  - Pilot (30 figures): all 3 annotators label the SAME 30 figures
  - Remaining figures split into 3 groups (G1, G2, G3):
      Annotator A → pilot + G1 + G2
      Annotator B → pilot + G2 + G3
      Annotator C → pilot + G1 + G3
    → every non-pilot figure is labeled by exactly 2 annotators

Usage:
    python scripts/prepare_annotation.py
    python scripts/prepare_annotation.py --pilot-size 30 --seed 42
"""

import argparse
import json
import random
from collections import Counter
from pathlib import Path


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--pilot-size", type=int, default=30)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--figures-jsonl", default="data/processed/figures.jsonl")
    p.add_argument("--papers-jsonl", default="data/processed/papers.jsonl")
    p.add_argument("--out-dir", default="data/annotation")
    return p.parse_args()


def main():
    args = parse_args()
    random.seed(args.seed)

    figures = [json.loads(l) for l in open(args.figures_jsonl, encoding="utf-8")]
    papers = {
        json.loads(l)["paper_id"]: json.loads(l)["decision"]
        for l in open(args.papers_jsonl, encoding="utf-8")
    }

    for f in figures:
        f["_decision"] = papers.get(f["paper_id"], "unknown")

    # ── Stratified pilot sample ───────────────────────────────────────────────
    # 15 accept + 15 reject, balanced across figure types
    def stratified_sample(pool, n):
        by_type = {}
        for f in pool:
            by_type.setdefault(f["figure_type"], []).append(f)
        result = []
        types = sorted(by_type.keys())
        per_type = max(1, n // len(types))
        for t in types:
            result.extend(random.sample(by_type[t], min(per_type, len(by_type[t]))))
        # top up if needed
        remaining_pool = [f for f in pool if f not in result]
        while len(result) < n and remaining_pool:
            pick = random.choice(remaining_pool)
            result.append(pick)
            remaining_pool.remove(pick)
        return result[:n]

    accept_figs = [f for f in figures if f["_decision"] == "accept"]
    reject_figs = [f for f in figures if f["_decision"] == "reject"]

    half = args.pilot_size // 2
    pilot = (
        stratified_sample(accept_figs, half)
        + stratified_sample(reject_figs, args.pilot_size - half)
    )
    random.shuffle(pilot)

    pilot_keys = {(f["paper_id"], f["figure_id"]) for f in pilot}
    remaining = [
        f for f in figures if (f["paper_id"], f["figure_id"]) not in pilot_keys
    ]
    random.shuffle(remaining)

    # ── Split remaining into 3 equal groups ──────────────────────────────────
    n = len(remaining)
    g1 = remaining[: n // 3]
    g2 = remaining[n // 3 : 2 * n // 3]
    g3 = remaining[2 * n // 3 :]

    batches = {
        "A": (pilot, g1 + g2),
        "B": (pilot, g2 + g3),
        "C": (pilot, g1 + g3),
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*55}")
    print(f"Annotation batch assignment  (seed={args.seed})")
    print(f"{'='*55}")
    print(f"Total figures  : {len(figures)}")
    print(f"Pilot batch    : {len(pilot)} (same for all 3 annotators)")
    print(f"Remaining      : {len(remaining)} → split into 3 groups")
    print(f"  G1={len(g1)}, G2={len(g2)}, G3={len(g3)}")
    print()

    for name, (pilot_part, formal_part) in batches.items():
        items = []
        for f in pilot_part + formal_part:
            item = {k: v for k, v in f.items() if not k.startswith("_")}
            item["is_pilot"] = (f["paper_id"], f["figure_id"]) in pilot_keys
            items.append(item)

        path = out_dir / f"batch_{name}.json"
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

        type_dist = Counter(i["figure_type"] for i in items)
        dec_dist = Counter(papers.get(i["paper_id"], "?") for i in items)
        print(
            f"Batch {name}: {len(items):4d} figures  "
            f"(pilot={len(pilot_part)}, formal={len(formal_part)})  "
            f"accept={dec_dist['accept']} reject={dec_dist['reject']}"
        )
        print(f"         types: { {k: v for k, v in type_dist.most_common()} }")

    # Save pilot separately for reference
    pilot_items = [
        {k: v for k, v in f.items() if not k.startswith("_")} for f in pilot
    ]
    (out_dir / "pilot.json").write_text(
        json.dumps(pilot_items, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nPilot file : {out_dir}/pilot.json")
    print(f"Batch files: {out_dir}/batch_A.json  batch_B.json  batch_C.json")
    print(f"{'='*55}")
    print("\nNext step:")
    print("  cd /Users/iso/Desktop/capstone/pachong")
    print("  python -m http.server 8080")
    print("  Open: http://localhost:8080/annotation/annotate.html?batch=A")


if __name__ == "__main__":
    main()
