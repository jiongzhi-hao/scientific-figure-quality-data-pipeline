"""
Full pipeline:
  1. Crawl ICLR 2024 papers from HuggingFace + PDFs from arXiv
  2. Extract figures (skips bar/line charts)
  3. Verify ≥4000 papers with ≥1 figure

Usage:
    python run_pipeline.py           # full run (7404 papers)
    python run_pipeline.py --test    # smoke test: 10 papers
    python run_pipeline.py --skip-crawl
    python run_pipeline.py --skip-figs
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR   = Path(__file__).parent
TARGET       = 4000


def run(cmd: list, label: str) -> None:
    print(f"\n{'='*64}\n  {label}\n{'='*64}", flush=True)
    r = subprocess.run(cmd, cwd=str(SCRIPT_DIR))
    if r.returncode != 0:
        print(f"[WARNING] exited {r.returncode}")


def verify(papers_jsonl: Path, figures_jsonl: Path):
    paper_ids = set()
    if figures_jsonl.exists():
        with open(figures_jsonl, encoding="utf-8") as f:
            for line in f:
                try:
                    paper_ids.add(json.loads(line)["paper_id"])
                except Exception:
                    pass
    n = len(paper_ids)
    total = sum(1 for _ in open(papers_jsonl)) if papers_jsonl.exists() else 0
    print(f"\n  Total papers in jsonl   : {total}")
    print(f"  Papers with ≥1 figure   : {n}")
    status = "✓" if n >= TARGET else "✗"
    print(f"  {status} Target {TARGET}  ({'reached' if n >= TARGET else f'need {TARGET - n} more'})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--test",       action="store_true")
    p.add_argument("--skip-crawl", action="store_true")
    p.add_argument("--skip-figs",  action="store_true")
    p.add_argument(
        "--output-root",
        default=os.getenv("FIGURE_DATA_ROOT", str(SCRIPT_DIR / "data")),
        help="Directory for papers.jsonl, figures.jsonl, PDFs, and extracted figures.",
    )
    args = p.parse_args()

    output_root = Path(args.output_root).expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    papers_jsonl = output_root / "papers.jsonl"
    figures_jsonl = output_root / "figures.jsonl"

    # ── Step 1: Crawl ─────────────────────────────────────────────
    if not args.skip_crawl:
        cmd = [
            sys.executable,
            "scripts/crawl_openreview.py",
            "--workers",
            "4",
            "--output-root",
            str(output_root),
        ]
        if args.test:
            cmd.append("--test")
        run(cmd, "Step 1 · Crawl ICLR 2024 from HuggingFace + arXiv PDFs")

    # ── Step 2: Extract figures ────────────────────────────────────
    if not args.skip_figs:
        run(
            [sys.executable, "scripts/extract_figures.py",
             "--papers-jsonl", str(papers_jsonl),
             "--figures-jsonl", str(figures_jsonl)],
            "Step 2 · Extract figures",
        )

    # ── Step 3: Verify ─────────────────────────────────────────────
    print(f"\n{'='*64}\n  Step 3 · Verification\n{'='*64}")
    verify(papers_jsonl, figures_jsonl)


if __name__ == "__main__":
    main()
