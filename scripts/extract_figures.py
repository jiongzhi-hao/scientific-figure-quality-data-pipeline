"""
Extract figures and context from downloaded PDFs.

Usage:
    python scripts/extract_figures.py
    python scripts/extract_figures.py --papers-jsonl data/processed/papers.jsonl
    python scripts/extract_figures.py --limit 5   # quick test on first 5 papers
"""

import argparse
import io
import os
import re
from collections import Counter
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image
from tqdm import tqdm

import sys
sys.path.insert(0, str(Path(__file__).parent))
from utils import setup_logger, append_jsonl, load_jsonl

# ── Constants ──────────────────────────────────────────────────────────────────
DEFAULT_OUTPUT_ROOT = Path(os.getenv("FIGURE_DATA_ROOT", Path.cwd() / "data"))
DEFAULT_FIGURES_JSONL = DEFAULT_OUTPUT_ROOT / "figures.jsonl"
MIN_DIM = 80          # pixels — discard smaller images
MAX_FIGURE_HEIGHT_PT = 260  # max crop height above caption in PDF points (~3.6 inches)
TEXT_WHITE_THRESHOLD = 230  # grayscale threshold for "white/background" pixels
MAX_WHITE_RATIO = 0.94      # regions with >94% white pixels are likely blank/text

# Figure types to discard (data visualizations like bar/line charts)
SKIP_FIGURE_TYPES = {"result_chart", "data_visualization"}
CAPTION_RE = re.compile(
    r"(Fig(?:ure)?\.?\s*\d+[a-z]?)\s*[.:：](.*?)(?=\n\n|\Z|Fig(?:ure)?\.?\s*\d|Table\s*\d)",
    re.IGNORECASE | re.DOTALL,
)
CITE_RE = re.compile(r"\b(Fig(?:ure)?\.?\s*\d+[a-z]?)\b", re.IGNORECASE)

FIGURE_TYPE_RULES = [
    (re.compile(r"architecture|framework|pipeline|overview|system", re.I), "architecture_diagram"),
    (re.compile(r"result|comparison|performance|accuracy|ablation|benchmark", re.I), "result_chart"),
    (re.compile(r"example|sample|qualitative|visualization|illustrat", re.I), "qualitative_example"),
    (re.compile(r"distribution|histogram|t-sne|tsne|embedding|scatter", re.I), "data_visualization"),
]

logger = setup_logger("extract", log_file="extract_figures.log")


# ── Image quality filter ───────────────────────────────────────────────────────

def is_text_or_blank(pil_img: Image.Image) -> bool:
    """
    Return True if the image region is mostly white/blank or looks like a
    text block rather than a figure. Used to skip low-quality extractions.
    """
    small = pil_img.resize((120, 120)).convert("L")
    pixels = small.getdata()
    white = sum(1 for p in pixels if p > TEXT_WHITE_THRESHOLD)
    return white / len(pixels) > MAX_WHITE_RATIO


# ── Text utilities ─────────────────────────────────────────────────────────────

def classify_figure_type(caption: str) -> str:
    for pattern, label in FIGURE_TYPE_RULES:
        if pattern.search(caption):
            return label
    return "other"


def extract_full_text_blocks(doc: fitz.Document) -> list[dict]:
    """
    Return a list of text blocks with page index, bbox, text, and font info.
    Each block: {"page": int, "bbox": tuple, "text": str, "size": float, "bold": bool}
    """
    blocks = []
    for page_idx, page in enumerate(doc):
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:  # 0 = text
                continue
            lines_text = []
            max_size = 0.0
            is_bold = False
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    lines_text.append(span["text"])
                    if span["size"] > max_size:
                        max_size = span["size"]
                    flags = span.get("flags", 0)
                    if flags & 2**4:  # bold flag
                        is_bold = True
            text = " ".join(lines_text).strip()
            if not text:
                continue
            blocks.append({
                "page": page_idx,
                "bbox": block["bbox"],
                "text": text,
                "size": max_size,
                "bold": is_bold,
            })
    return blocks


def build_paragraphs(blocks: list[dict]) -> list[str]:
    """Heuristically join adjacent text blocks into paragraphs."""
    paragraphs = []
    buf = []
    prev_page = -1
    for b in blocks:
        if b["page"] != prev_page and buf:
            paragraphs.append(" ".join(buf))
            buf = []
        buf.append(b["text"])
        prev_page = b["page"]
    if buf:
        paragraphs.append(" ".join(buf))
    return paragraphs


def find_captions(blocks: list[dict]) -> list[dict]:
    """
    Return list of {"key": "Figure 1", "text": full caption, "page": int, "bbox": tuple}.
    Merges continuation lines below the initial caption line.
    """
    captions = []
    i = 0
    while i < len(blocks):
        b = blocks[i]
        m = re.match(r"(Fig(?:ure)?\.?\s*\d+[a-z]?)\s*[.:：](.*)", b["text"], re.IGNORECASE)
        if m:
            key = re.sub(r"\s+", " ", m.group(1)).strip()
            caption_parts = [b["text"]]
            # absorb continuation lines on same/adjacent page (font size similar, not a new header)
            j = i + 1
            while j < len(blocks) and blocks[j]["page"] <= b["page"] + 1:
                nb = blocks[j]
                # Stop if next block looks like a new section header or another figure/table
                if (
                    re.match(r"(Fig(?:ure)?|Table)\s*\d+", nb["text"], re.I)
                    or (nb["bold"] and nb["size"] >= b["size"] * 1.05)
                    or nb["size"] > b["size"] * 1.3
                ):
                    break
                # Stop if next block is far below on a different page
                if nb["page"] > b["page"]:
                    break
                caption_parts.append(nb["text"])
                j += 1
            captions.append({
                "key": key,
                "text": " ".join(caption_parts),
                "page": b["page"],
                "bbox": b["bbox"],
            })
            i = j
        else:
            i += 1
    return captions


def find_section_titles(blocks: list[dict]) -> list[dict]:
    """Heuristically identify section headers by font size + bold."""
    if not blocks:
        return []
    sizes = [b["size"] for b in blocks]
    median_size = sorted(sizes)[len(sizes) // 2]
    headers = []
    for b in blocks:
        if b["size"] >= median_size * 1.15 or (b["bold"] and b["size"] >= median_size):
            # Exclude caption-like blocks
            if re.match(r"(Fig(?:ure)?|Table)\s*\d+", b["text"], re.I):
                continue
            # Short enough to be a title
            if len(b["text"]) < 100:
                headers.append(b)
    return headers


def get_section_for_page(section_blocks: list[dict], page: int) -> str:
    """Return the most recent section title at or before the given page."""
    title = ""
    for b in section_blocks:
        if b["page"] <= page:
            title = b["text"]
        else:
            break
    return title


def find_citing_paragraphs(paragraphs: list[str], fig_key: str) -> list[str]:
    """
    Find all paragraphs that cite fig_key (e.g. "Figure 1").
    Matches "Figure 1", "Fig. 1", "Fig 1" case-insensitively.
    """
    # Normalize key: "Figure 1" → digit
    digit_match = re.search(r"(\d+[a-z]?)", fig_key, re.I)
    if not digit_match:
        return []
    num = digit_match.group(1)
    pattern = re.compile(
        rf"\b(?:Fig(?:ure)?\.?\s*{re.escape(num)})\b",
        re.IGNORECASE,
    )
    return [p for p in paragraphs if pattern.search(p)]


# ── Image extraction ───────────────────────────────────────────────────────────

def extract_images_from_pdf(doc: fitz.Document, out_dir: Path) -> list[dict]:
    """
    Extract embedded images from PDF using PyMuPDF.
    Returns list of {"page": int, "bbox": tuple, "path": Path, "width": int, "height": int}.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    seen_xrefs = set()
    img_counter = 0

    for page_idx, page in enumerate(doc):
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)

            try:
                base_image = doc.extract_image(xref)
            except Exception:
                continue

            img_bytes = base_image["image"]
            w, h = base_image["width"], base_image["height"]

            if w < MIN_DIM or h < MIN_DIM:
                continue

            # Convert to PNG via Pillow for uniformity
            try:
                pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGBA" if base_image.get("colorspace", 3) == 4 else "RGB")
            except Exception:
                continue

            img_counter += 1
            fname = f"img_{img_counter:03d}.png"
            dest = out_dir / fname
            pil_img.save(dest, "PNG")

            # Attempt to get bbox on the page
            bbox = _get_image_bbox(page, xref)

            results.append({
                "page": page_idx,
                "bbox": bbox,
                "path": dest,
                "width": w,
                "height": h,
            })

    return results


def find_figure_top(
    page_blocks: list[dict],
    page_width: float,
    cap_page: int,
    cap_top_y: float,
) -> float:
    """
    Find the top boundary of the figure by locating the last *body-text* block above
    the caption. Body text is wide (>35% of page width); figure-internal labels
    (axis labels, legends) are narrow and are ignored.
    Falls back to MAX_FIGURE_HEIGHT_PT above the caption if no body text is found.
    """
    min_body_w = page_width * 0.35
    above = [
        b for b in page_blocks
        if b["page"] == cap_page
        and b["bbox"][3] < cap_top_y - 15          # ends well above caption
        and (b["bbox"][2] - b["bbox"][0]) >= min_body_w  # wide enough to be body text
        and not re.match(r"(Fig(?:ure)?|Table)\s*\d+", b["text"], re.I)
    ]
    if not above:
        return max(0.0, cap_top_y - MAX_FIGURE_HEIGHT_PT)

    nearest = max(above, key=lambda b: b["bbox"][3])
    fig_top = nearest["bbox"][3] + 6

    min_top = max(0.0, cap_top_y - MAX_FIGURE_HEIGHT_PT)
    return max(fig_top, min_top)


def render_figure_regions(
    doc: fitz.Document,
    captions: list[dict],
    blocks: list[dict],
    out_dir: Path,
    dpi: int = 150,
) -> list[dict]:
    """
    Render each figure as a page screenshot cropped to the region above its caption.
    Always used (replaces embedded-bitmap extraction) so vector figures are captured whole.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    img_counter = 0

    for cap_idx, cap in enumerate(captions):
        page_idx = cap["page"]
        cap_bbox = cap.get("bbox")
        if cap_bbox is None:
            continue

        page = doc[page_idx]
        page_rect = page.rect

        cap_top_y = cap_bbox[1]
        fig_top_y = find_figure_top(blocks, page_rect.width, page_idx, cap_top_y)
        fig_bot_y = cap_top_y - 4

        if fig_bot_y - fig_top_y < 15:
            continue

        # Use caption x-range with small margin instead of full page width,
        # so two-column layouts don't bleed into the adjacent column.
        margin = (page_rect.x1 - page_rect.x0) * 0.05
        clip_x0 = max(page_rect.x0, cap_bbox[0] - margin)
        clip_x1 = min(page_rect.x1, cap_bbox[2] + margin)
        # If caption spans >70% of page width it's single-column — use full width
        if (cap_bbox[2] - cap_bbox[0]) / (page_rect.x1 - page_rect.x0) > 0.7:
            clip_x0, clip_x1 = page_rect.x0, page_rect.x1

        clip = fitz.Rect(clip_x0, fig_top_y, clip_x1, fig_bot_y)
        try:
            pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
        except Exception:
            continue

        w, h = pix.width, pix.height
        if w < MIN_DIM or h < MIN_DIM:
            continue

        try:
            pil_img = Image.frombytes("RGB", [w, h], pix.samples)
        except Exception:
            continue

        if is_text_or_blank(pil_img):
            continue

        img_counter += 1
        fname = f"img_{img_counter:03d}.png"
        dest = out_dir / fname
        pil_img.save(dest, "PNG")

        results.append({
            "cap_idx": cap_idx,
            "page": page_idx,
            "bbox": (clip.x0, clip.y0, clip.x1, clip.y1),
            "path": dest,
            "width": w,
            "height": h,
        })

    return results


def _get_image_bbox(page: fitz.Page, xref: int) -> tuple | None:
    """Try to get the bounding box of an image on the page."""
    try:
        for img_block in page.get_text("dict")["blocks"]:
            if img_block.get("type") == 1 and img_block.get("number") == xref:
                return tuple(img_block["bbox"])
        # Fallback: iterate image list
        for item in page.get_images(full=True):
            if item[0] == xref:
                clip = page.get_image_rects(xref)
                if clip:
                    r = clip[0]
                    return (r.x0, r.y0, r.x1, r.y1)
    except Exception:
        pass
    return None


# ── Caption ↔ Image matching ──────────────────────────────────────────────────

def match_images_to_captions(
    images: list[dict],
    captions: list[dict],
) -> list[dict]:
    """
    Match each caption to the closest image on the same or adjacent page.
    Returns augmented caption dicts with an "image_idx" field (or None).
    """
    for cap in captions:
        best_idx = None
        best_dist = float("inf")
        for i, img in enumerate(images):
            page_diff = abs(img["page"] - cap["page"])
            if page_diff > 1:
                continue
            if img["bbox"] is None or cap["bbox"] is None:
                dist = page_diff * 1e6
            else:
                # Vertical distance: caption should be just below image
                cap_y = cap["bbox"][1]
                img_y_bottom = img["bbox"][3]
                vert_dist = cap_y - img_y_bottom  # positive = caption below image (good)
                if vert_dist < -20:  # caption is above image — unlikely match
                    vert_dist = abs(vert_dist) + 500
                # Horizontal overlap bonus: reward when caption x-range overlaps image x-range
                cap_x0, cap_x1 = cap["bbox"][0], cap["bbox"][2]
                img_x0, img_x1 = img["bbox"][0], img["bbox"][2]
                overlap = max(0, min(cap_x1, img_x1) - max(cap_x0, img_x0))
                h_penalty = 0 if overlap > 10 else 200
                dist = abs(vert_dist) + h_penalty + page_diff * 1e4
            if dist < best_dist:
                best_dist = dist
                best_idx = i
        cap["image_idx"] = best_idx
    return captions


# ── Per-paper pipeline ─────────────────────────────────────────────────────────

def process_paper(paper: dict) -> list[dict]:
    """
    Process a single paper: extract figures + metadata.
    Returns list of figure-level dicts.
    """
    pdf_path = Path(paper["pdf_path"])
    paper_id = paper["paper_id"]

    if not pdf_path.exists():
        logger.warning(f"PDF not found: {pdf_path}")
        return []

    figures_dir = pdf_path.parent / "figures"

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as e:
        logger.error(f"Cannot open {pdf_path}: {e}")
        return []

    try:
        blocks = extract_full_text_blocks(doc)
        paragraphs = build_paragraphs(blocks)
        captions = find_captions(blocks)
        section_blocks = find_section_titles(blocks)

        # Always render page regions — captures vector figures, diagrams, and
        # mixed content completely. Embedded-bitmap extraction only yields small
        # sub-images inside complex figures and is no longer used.
        figure_captions_only = [
            c for c in captions if not re.match(r"Table\s*\d+", c["key"], re.I)
        ]
        raw_images = render_figure_regions(doc, figure_captions_only, blocks, figures_dir)
    except Exception as e:
        logger.error(f"Extraction error for {paper_id}: {e}")
        return []
    finally:
        doc.close()

    # Build cap_idx → img mapping from render results
    img_by_cap = {img["cap_idx"]: img for img in raw_images}

    figures = []
    for fig_num, (cap_idx, cap) in enumerate(enumerate(figure_captions_only), start=1):
        img = img_by_cap.get(cap_idx)
        if img is None:
            continue

        fig_id = f"fig_{fig_num:02d}"
        # Rename extracted image to fig_XX.png
        old_path: Path = img["path"]
        new_path = figures_dir / f"{fig_id}.png"
        try:
            old_path.rename(new_path)
            img["path"] = new_path
        except Exception:
            new_path = old_path  # keep original name if rename fails

        section = get_section_for_page(section_blocks, cap["page"])
        citing = find_citing_paragraphs(paragraphs, cap["key"])
        fig_type = classify_figure_type(cap["text"])

        # Discard data visualization figures (bar charts, line charts, etc.)
        if fig_type in SKIP_FIGURE_TYPES:
            try:
                img["path"].unlink(missing_ok=True)
            except Exception:
                pass
            continue

        # nearby_context: 2 paragraphs preceding the citing paragraphs
        nearby = []
        for para in paragraphs:
            if para in citing:
                idx = paragraphs.index(para)
                nearby.extend(paragraphs[max(0, idx - 2): idx])
        nearby = list(dict.fromkeys(nearby))[:4]  # deduplicate, limit

        figures.append({
            "paper_id": paper_id,
            "figure_id": fig_id,
            "figure_image_path": str(new_path),
            "figure_type": fig_type,
            "caption_text": cap["text"],
            "citing_paragraphs": citing,
            "section_title": section,
            "nearby_context": nearby,
        })

    return figures


# ── Main ───────────────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(description="Extract figures from downloaded PDFs")
    p.add_argument("--papers-jsonl", default="data/processed/papers.jsonl",
                   help="Path to papers.jsonl (default: data/processed/papers.jsonl)")
    p.add_argument("--figures-jsonl", default=str(DEFAULT_FIGURES_JSONL),
                   help="Path to output figures.jsonl")
    p.add_argument("--limit", type=int, default=None,
                   help="Process only the first N papers (for testing)")
    p.add_argument("--overwrite", action="store_true",
                   help="Re-extract even if figure records already exist for a paper")
    return p.parse_args()


def main():
    args = parse_args()
    figures_jsonl = Path(args.figures_jsonl)
    figures_jsonl.parent.mkdir(parents=True, exist_ok=True)

    papers = load_jsonl(Path(args.papers_jsonl))
    if not papers:
        logger.error(f"No papers found in {args.papers_jsonl}")
        return

    if args.limit:
        papers = papers[: args.limit]
        logger.info(f"Processing first {args.limit} papers (test mode)")

    # Build set of already-processed paper IDs
    existing_figures = load_jsonl(figures_jsonl)
    processed_ids: set[str] = set()
    if not args.overwrite:
        processed_ids = {f["paper_id"] for f in existing_figures}
        logger.info(f"Already extracted figures for {len(processed_ids)} papers")

    type_counter: Counter = Counter()
    total_figures = 0
    papers_with_figures = 0

    for paper in tqdm(papers, desc="Extracting figures"):
        if not paper.get("pdf_downloaded", False) and not Path(paper["pdf_path"]).exists():
            logger.debug(f"Skipping {paper['paper_id']} — PDF not available")
            continue
        if paper["paper_id"] in processed_ids:
            continue

        figures = process_paper(paper)

        for fig in figures:
            append_jsonl(figures_jsonl, fig)
            type_counter[fig["figure_type"]] += 1

        total_figures += len(figures)
        if figures:
            papers_with_figures += 1

    # ── Summary ──────────────────────────────────────────────────────────────
    papers_processed = len(papers) - len(processed_ids)
    print("\n" + "=" * 60)
    print("EXTRACTION SUMMARY")
    print("=" * 60)
    print(f"Papers processed this run : {papers_processed}")
    print(f"Papers with ≥1 figure      : {papers_with_figures}")
    print(f"Total figures extracted   : {total_figures}")
    if papers_with_figures:
        print(f"Avg figures per paper     : {total_figures / papers_with_figures:.1f}")
    print("\nFigure type distribution:")
    for ftype, count in type_counter.most_common():
        print(f"  {ftype:<25s} {count}")
    print("=" * 60)


if __name__ == "__main__":
    main()
