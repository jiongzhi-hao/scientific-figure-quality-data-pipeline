"""Shared utilities for the paper crawling and figure extraction pipeline."""

import json
import logging
import time
from pathlib import Path


def setup_logger(name: str, log_file: str | None = None, level=logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    if log_file:
        fh = logging.FileHandler(log_file)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


def append_jsonl(path: Path, record: dict) -> None:
    """Append a single JSON record to a .jsonl file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    """Load all records from a .jsonl file."""
    if not path.exists():
        return []
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def retry(func, retries: int = 3, delay: float = 2.0, backoff: float = 2.0, logger=None):
    """Retry a callable with exponential backoff."""
    current_delay = delay
    for attempt in range(1, retries + 1):
        try:
            return func()
        except Exception as e:
            if attempt == retries:
                raise
            if logger:
                logger.warning(f"Attempt {attempt} failed: {e}. Retrying in {current_delay:.1f}s...")
            time.sleep(current_delay)
            current_delay *= backoff
