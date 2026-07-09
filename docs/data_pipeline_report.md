# JHAO Drive — `data` Folder Documentation

**Data Source:** OpenReview (ICLR 2024) + arXiv  
**Generated:** 2026-04-15 (cleaned: 2026-04-15)  
**Pipeline:** `pachong/data_run/run_pipeline.py`

---

## 1. Directory Structure

```
data/
├── papers.jsonl              # Paper metadata (one JSON record per line)
├── figures.jsonl             # Figure + context data (one JSON record per line)
├── crawl.log                 # Crawling phase log
├── extract.log               # Figure extraction phase log
├── pipeline.log              # Full pipeline run log
└── ICLR/
    └── 2024/
        └── <index_paper_title>/
            ├── paper.pdf     # Full-text PDF (downloaded from arXiv)
            ├── info.txt      # Metadata + peer reviews (human-readable)
            └── figures/
                └── fig_XX.png  # Figures extracted from PDF (PNG format)
```

---

## 2. Dataset Overview

> **Cleaning note:** `papers.jsonl` has been cleaned to retain only papers with at least one extracted figure (2,306 papers). The 5,098 papers without figures have been removed. `figures.jsonl` required no changes — it already only contained valid records.

| Metric | Value |
|--------|-------|
| Conference | ICLR 2024 |
| **Papers in papers.jsonl (after cleaning)** | **2,306** |
| Total figures | **10,464** |
| Average figures per paper | **4.5** |
| arXiv PDF download rate (original) | 34.1% (2,527 / 7,404) |

---

## 3. Acceptance Decisions (cleaned, 2,306 papers)

| Decision | Count | % of known |
|----------|-------|------------|
| Accept (poster) | 894 | 46.0% |
| Accept (spotlight) | 181 | 9.3% |
| Accept (oral) | 44 | 2.3% |
| **Total accepted** | **1,119** | **57.6%** |
| Reject | 831 | 42.8% |
| Decision unknown | 356 | — |

> **Note:** The acceptance rate (57.6%) is higher than the unfiltered set (39.4%), reflecting that accepted papers have higher arXiv coverage and thus higher PDF download success rates.

---

## 4. Review Score Statistics (cleaned)

| Metric | Value |
|--------|-------|
| Papers with scores | 2,291 |
| Mean rating | **5.61 / 10** |
| Median rating | **5.75** |

---

## 5. figures.jsonl Field Reference

This file contains structured figure-level data for model training: **10,464 records** across **2,306 papers**.

### 5.1 Field Overview

| Field | Type | Non-null Rate | Description |
|-------|------|---------------|-------------|
| `paper_id` | string | 100% | Unique paper ID, format: `ICLR_2024_XXXXX` |
| `figure_id` | string | 100% | Figure identifier, e.g. `fig_01`, `fig_02` |
| `figure_image_path` | string | 100% | Absolute path to PNG image file |
| `figure_type` | string | 100% | Figure type label (see 5.2) |
| `caption_text` | string | 100% | Full caption text (including inline citations) |
| `citing_paragraphs` | array | 100% | Body paragraphs that cite this figure |
| `section_title` | string | 100% | Section heading where the figure appears |
| `nearby_context` | array | 100% | Up to 4 body paragraphs preceding the citation |

> **Key advantage over pachong_v1 (NeurIPS 2021):** All fields are **100% populated** — no missing captions, citing paragraphs, or context. This dataset is ready to use as a labelling target without any cleaning.

### 5.2 figure_type Distribution (Auto-classified)

| Type | Count | % | Description |
|------|-------|---|-------------|
| `architecture_diagram` | 3,786 | 36.2% | Model/system architecture, pipeline overviews |
| `other` | 3,777 | 36.1% | Figures that don't match other categories |
| `qualitative_example` | 2,901 | 27.7% | Qualitative examples, visualizations |

> **Classification method:** Keyword-based regex matching on caption text (not human-annotated). `result_chart` and `data_visualization` types (bar charts, line charts, etc.) are **filtered out** at extraction time and are not included in this dataset.

### 5.3 caption_text Statistics

| Metric | Value |
|--------|-------|
| Non-empty records | 10,464 (100%) |
| Mean length | **1,315 characters** |
| Median length | **614 characters** |

### 5.4 citing_paragraphs Statistics

| Metric | Value |
|--------|-------|
| Records with citing paragraphs | 10,464 (100%) |
| Mean paragraph count | **1.72** |

### 5.5 nearby_context Statistics

| Metric | Value |
|--------|-------|
| Records with context | 10,464 (100%) |
| Mean paragraph count | **2.73** (max 4) |

---

## 6. papers.jsonl Field Reference

One record per paper, containing full metadata.

| Field | Type | Description |
|-------|------|-------------|
| `paper_id` | string | Unique ID, format `ICLR_2024_XXXXX` |
| `venue` | string | Conference name (`ICLR`) |
| `year` | int | Year (`2024`) |
| `title` | string | Paper title |
| `abstract` | string | Abstract text |
| `forum_id` | string | OpenReview Forum ID |
| `arxiv_id` | string | arXiv ID (empty if not found) |
| `pdf_path` | string | Local PDF file path |
| `pdf_downloaded` | bool | Whether PDF was successfully downloaded |
| `decision` | string | Acceptance decision |
| `avg_rating` | float | Mean reviewer rating |
| `ratings` | array | Per-reviewer rating list |
| `reviews` | array | Full review content (rating, confidence, summary, strengths, weaknesses, questions) |

---

## 7. Comparison with HJZ Dataset

| Item | HJZ (prior run) | data (this dataset) |
|------|-----------------|---------------------|
| Conference | ICLR 2024 | ICLR 2024 |
| Total figures | 8,514 | **10,464** |
| Field completeness | ~100% | **100%** |
| Data format | Identical | Identical |

> The `HJZ` and `data` directories are fully format-compatible and can be merged.

---

## 8. Intended Use

This dataset is designed as the **labelling target** in a two-stage annotation pipeline, used together with pachong_v1 (NeurIPS 2021, human-annotated):

| Stage | Dataset | Role |
|-------|---------|------|
| Training set | pachong_v1, cleaned (records with non-empty captions, ~4,569 records) | Trains annotation model |
| Labelling target | This dataset (10,464 records, fully populated) | Receives model-predicted labels |
| Input features | `caption_text` + `citing_paragraphs` (text) or figure image (multimodal) | Feature inputs to model |
| Prediction target | `figure_type` (refined classification, replacing keyword heuristics) | Model output |

Both datasets cover the same domain (ML/AI conference papers), so domain shift is minimal and the trained model should transfer well.

---

## 9. Notes

- Image paths are **absolute paths**. If this drive is mounted on a different machine or mount point, the `figure_image_path` field must be updated accordingly.
- The `ICLR/2024/` folder contains PDF files and is several tens of GB in total size.
- `result_chart` and `data_visualization` figures (bar charts, line graphs, scatter plots, etc.) are excluded from `figures.jsonl` — they were filtered during extraction to focus on structural and qualitative figures.
- This dataset is **not** a replacement for the HJZ dataset; both can be used together.
