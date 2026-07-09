"""
OpenReview crawler using HuggingFace datasets (no direct API calls needed).

Data sources:
  - smallari/openreview-iclr2024-peer-reviews-RAW  (ICLR 2024, 7404 papers)
  - PDF downloaded from arXiv by title search

Each paper folder contains:
  paper.pdf   — full paper PDF
  info.txt    — meta + decision + scores + full reviews (human-readable)

papers.jsonl (USB root) records every paper with all fields.

Usage:
    python scripts/crawl_openreview.py                  # all papers
    python scripts/crawl_openreview.py --limit 20       # test run
    python scripts/crawl_openreview.py --skip-pdf       # metadata only
"""

import argparse
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from tqdm import tqdm
from urllib3.util.retry import Retry

import sys
sys.path.insert(0, str(Path(__file__).parent))
from utils import setup_logger, load_jsonl

# ── Config ─────────────────────────────────────────────────────────────────────
DEFAULT_OUTPUT_ROOT = Path(os.getenv("FIGURE_DATA_ROOT", Path.cwd() / "data"))
HF_DATASET   = "smallari/openreview-iclr2024-peer-reviews-RAW"
ARXIV_NS     = "http://www.w3.org/2005/Atom"
ARXIV_DELAY  = 3.5   # seconds between arXiv search requests (rate limit)

logger = setup_logger("crawl", log_file="crawl.log")

# ── Thread-safe locks ──────────────────────────────────────────────────────────
_write_lock   = Lock()
_arxiv_lock   = Lock()   # serialise arXiv searches to respect rate limit
_last_arxiv   = [0.0]


# ── HTTP session ───────────────────────────────────────────────────────────────
def _make_session() -> requests.Session:
    s = requests.Session()
    s.mount("https://", HTTPAdapter(
        max_retries=Retry(total=5, backoff_factor=1.5, status_forcelist=[500, 502, 503, 504])
    ))
    s.headers["User-Agent"] = "Mozilla/5.0 (compatible; research-crawler/1.0)"
    return s

_session_lock = Lock()
_global_session: Optional[requests.Session] = None

def _session() -> requests.Session:
    global _global_session
    with _session_lock:
        if _global_session is None:
            _global_session = _make_session()
        return _global_session


# ── Score parsing ──────────────────────────────────────────────────────────────
def _parse_score(raw: str) -> Optional[float]:
    if not raw:
        return None
    m = re.match(r"(\d+(?:\.\d+)?)", str(raw).strip())
    return float(m.group(1)) if m else None


# ── info.txt builder ───────────────────────────────────────────────────────────
def _build_info_txt(paper: dict) -> str:
    lines = []

    # ── META ──────────────────────────────────────────────────────
    lines += [
        "=" * 64,
        "META",
        "=" * 64,
        f"Title    : {paper.get('title', '')}",
        f"Venue    : {paper.get('venue', '')}  {paper.get('year', '')}",
        f"Forum ID : {paper.get('forum_id', '')}",
        f"Authors  : {', '.join(paper.get('authors', []))}",
        f"Keywords : {', '.join(paper.get('keywords', []))}",
        "",
        "Abstract :",
        paper.get("abstract", ""),
        "",
    ]

    # ── DECISION ──────────────────────────────────────────────────
    lines += [
        "=" * 64,
        "DECISION",
        "=" * 64,
        paper.get("decision", "(not found)"),
        "",
    ]

    # ── SCORES ────────────────────────────────────────────────────
    reviews = paper.get("reviews", [])
    scores = [_parse_score(r.get("rating", "")) for r in reviews]
    scores = [s for s in scores if s is not None]
    lines += ["=" * 64, "SCORES", "=" * 64]
    if scores:
        for i, (r, s) in enumerate(zip(reviews, [_parse_score(r.get("rating","")) for r in reviews]), 1):
            if s is None:
                continue
            conf = r.get("confidence", "")
            lines.append(f"Reviewer {i}: rating={s}  confidence={conf}")
        lines.append(f"Average rating: {sum(scores)/len(scores):.2f}")
    else:
        lines.append("(no scores)")
    lines.append("")

    # ── REVIEWS ───────────────────────────────────────────────────
    lines += ["=" * 64, "REVIEWS", "=" * 64]
    if reviews:
        for i, r in enumerate(reviews, 1):
            lines += [
                f"--- Review {i} ---",
                f"Rating     : {r.get('rating', '')}",
                f"Confidence : {r.get('confidence', '')}",
                f"Summary    : {r.get('summary', '')}",
                "",
                f"Strengths  :\n{r.get('strengths', '')}",
                "",
                f"Weaknesses :\n{r.get('weaknesses', '')}",
                "",
                f"Questions  :\n{r.get('questions', '')}",
                "",
            ]
    else:
        lines.append("(no reviews)")

    return "\n".join(lines)


# ── arXiv PDF ──────────────────────────────────────────────────────────────────
def _search_arxiv(title: str) -> Optional[str]:
    """Return arXiv ID for best title match, or None."""
    with _arxiv_lock:
        elapsed = time.time() - _last_arxiv[0]
        if elapsed < ARXIV_DELAY:
            time.sleep(ARXIV_DELAY - elapsed)
        _last_arxiv[0] = time.time()

    query = f'ti:"{title}"'
    try:
        resp = _session().get(
            "https://export.arxiv.org/api/query",
            params={"search_query": query, "max_results": 3, "sortBy": "relevance"},
            timeout=(10, 20),
        )
        if resp.status_code != 200:
            return None
        root = ET.fromstring(resp.text)
        entries = root.findall(f"{{{ARXIV_NS}}}entry")
        for entry in entries:
            arxiv_title_el = entry.find(f"{{{ARXIV_NS}}}title")
            if arxiv_title_el is None:
                continue
            arxiv_title = re.sub(r"\s+", " ", arxiv_title_el.text or "").strip().lower()
            query_title = re.sub(r"\s+", " ", title).strip().lower()
            # Accept if titles are sufficiently similar
            if arxiv_title == query_title or query_title in arxiv_title or arxiv_title in query_title:
                id_el = entry.find(f"{{{ARXIV_NS}}}id")
                m = re.search(r"abs/(\d+\.\d+)", id_el.text or "")
                if m:
                    return m.group(1)
    except Exception as e:
        logger.debug(f"arXiv search error ({title[:40]}): {e}")
    return None


def _download_pdf(arxiv_id: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(dest) + ".tmp")
    try:
        resp = _session().get(
            f"https://arxiv.org/pdf/{arxiv_id}",
            timeout=(20, 180),
            stream=True,
        )
        if resp.status_code != 200:
            return False
        with open(tmp, "wb") as fh:
            for chunk in resp.iter_content(65536):
                if chunk:
                    fh.write(chunk)
        if tmp.stat().st_size < 5000:
            tmp.unlink(missing_ok=True)
            return False
        tmp.replace(dest)
        return True
    except Exception as e:
        logger.debug(f"PDF download error ({arxiv_id}): {e}")
        tmp.unlink(missing_ok=True)
        return False


# ── Per-paper processing ───────────────────────────────────────────────────────
def process_paper(
    idx: int,
    row: dict,
    existing_ids: set,
    skip_pdf: bool,
    data_root: Path,
    papers_jsonl: Path,
) -> Optional[dict]:
    """Process one HuggingFace row → save info.txt + PDF, return jsonl record."""

    forum_id = str(row.get("paper_id", ""))
    paper_id = f"ICLR_2024_{idx:05d}"

    if paper_id in existing_ids:
        return None

    title    = str(row.get("title", "") or "").strip()
    abstract = str(row.get("abstract", "") or "").strip()
    decision = str(row.get("decision", "") or "").strip()

    # Normalise reviews
    reviews = []
    for rev in (row.get("reviews") or []):
        if not isinstance(rev, dict):
            continue
        reviews.append({
            "rating":     str(rev.get("rating", "") or "").strip(),
            "confidence": str(rev.get("confidence", "") or "").strip(),
            "summary":    str(rev.get("summary", "") or "").strip(),
            "strengths":  str(rev.get("strengths", "") or "").strip(),
            "weaknesses": str(rev.get("weaknesses", "") or "").strip(),
            "questions":  str(rev.get("questions", "") or "").strip(),
        })

    scores = [_parse_score(r["rating"]) for r in reviews]
    scores = [s for s in scores if s is not None]

    # ── Folder ────────────────────────────────────────────────────
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)
    safe = re.sub(r"_+", "_", safe).strip("_. ")[:80] or "untitled"
    paper_dir = data_root / f"{idx:05d}_{safe}"
    paper_dir.mkdir(parents=True, exist_ok=True)

    # ── info.txt ──────────────────────────────────────────────────
    info_path = paper_dir / "info.txt"
    paper_meta = {
        "title":    title,
        "abstract": abstract,
        "authors":  [],
        "keywords": [],
        "venue":    "ICLR",
        "year":     2024,
        "forum_id": forum_id,
        "decision": decision,
        "reviews":  reviews,
    }
    if not info_path.exists():
        info_path.write_text(_build_info_txt(paper_meta), encoding="utf-8")

    # ── PDF via arXiv ─────────────────────────────────────────────
    pdf_path  = paper_dir / "paper.pdf"
    arxiv_id  = None
    pdf_ok    = pdf_path.exists() and pdf_path.stat().st_size > 5000

    if not pdf_ok and not skip_pdf and title:
        arxiv_id = _search_arxiv(title)
        if arxiv_id:
            pdf_ok = _download_pdf(arxiv_id, pdf_path)

    record = {
        "paper_id":       paper_id,
        "venue":          "ICLR",
        "year":           2024,
        "title":          title,
        "abstract":       abstract,
        "authors":        [],
        "keywords":       [],
        "forum_id":       forum_id,
        "arxiv_id":       arxiv_id or "",
        "pdf_path":       str(pdf_path),
        "info_path":      str(info_path),
        "pdf_downloaded": pdf_ok,
        "decision":       decision,
        "avg_rating":     round(sum(scores) / len(scores), 2) if scores else None,
        "ratings":        scores,
        "reviews":        reviews,
    }

    with _write_lock:
        with open(papers_jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return record


# ── Main ───────────────────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Build ICLR 2024 dataset from HuggingFace + arXiv")
    p.add_argument("--limit",    type=int,  default=None,  help="Max papers (default: all 7404)")
    p.add_argument("--workers",  type=int,  default=4,     help="Parallel workers (default: 4)")
    p.add_argument("--skip-pdf", action="store_true",      help="Skip PDF download")
    p.add_argument("--test",     action="store_true",      help="Quick test: 10 papers")
    p.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT),
                   help="Directory for papers.jsonl, logs, PDFs, and extracted assets")
    return p.parse_args()


def main():
    args = parse_args()
    if args.test:
        args.limit = 10

    output_root = Path(args.output_root).expanduser().resolve()
    data_root = output_root / "ICLR" / "2024"
    papers_jsonl = output_root / "papers.jsonl"
    output_root.mkdir(parents=True, exist_ok=True)
    data_root.mkdir(parents=True, exist_ok=True)

    # Resume support
    existing_ids = {r["paper_id"] for r in load_jsonl(papers_jsonl)}
    logger.info(f"Resuming: {len(existing_ids)} papers already processed")

    # Load dataset
    print("Loading HuggingFace dataset...", flush=True)
    from datasets import load_dataset
    ds = load_dataset(HF_DATASET, split="raw")
    rows = list(ds)
    if args.limit:
        rows = rows[:args.limit]
    print(f"Dataset loaded: {len(rows)} papers", flush=True)

    # Process
    stats = {"pdf_ok": 0, "pdf_fail": 0, "skipped": 0}

    with tqdm(total=len(rows), desc="Processing") as pbar:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(process_paper, idx + 1, row, existing_ids, args.skip_pdf, data_root, papers_jsonl): idx
                for idx, row in enumerate(rows)
            }
            for future in as_completed(futures):
                try:
                    rec = future.result()
                    if rec is None:
                        stats["skipped"] += 1
                    elif rec["pdf_downloaded"]:
                        stats["pdf_ok"] += 1
                    else:
                        stats["pdf_fail"] += 1
                except Exception as e:
                    logger.warning(f"Paper failed: {e}")
                    stats["pdf_fail"] += 1
                pbar.update(1)

    total = sum(1 for _ in open(papers_jsonl)) if papers_jsonl.exists() else 0
    print(f"\n{'='*64}")
    print(f"  Done.  Total in papers.jsonl : {total}")
    print(f"  PDF downloaded               : {stats['pdf_ok']}")
    print(f"  PDF not found on arXiv       : {stats['pdf_fail']}")
    print(f"  Skipped (already done)       : {stats['skipped']}")
    print(f"{'='*64}")


if __name__ == "__main__":
    main()
