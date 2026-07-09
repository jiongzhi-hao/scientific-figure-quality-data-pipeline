# Scientific Figure Quality Data Pipeline

This repository is a public portfolio version of my data-team contribution to a University of Sydney capstone project on multimodal scientific figure quality assessment.

The original team repository is hosted on the University of Sydney GitHub Enterprise and is not publicly accessible. This version keeps the reproducible data workflow, annotation tooling, schema documentation, and small synthetic samples, while excluding private team files, raw PDFs, large datasets, generated logs, and internal assessment materials.

## My Role

**Data Lead / Data Engineer**

I was responsible for the end-to-end data workflow: paper crawling, PDF collection, figure extraction, annotation workflow design, dataset schema design, data cleaning, and ML-ready dataset preparation.

My main contributions included:

- Built an OpenReview paper crawling and PDF download pipeline.
- Implemented scientific figure extraction with captions, citing paragraphs, section titles, and nearby context.
- Designed the data schema for figure-level multimodal samples.
- Built a browser-based annotation tool for multi-dimensional figure quality scoring.
- Prepared cleaned JSONL datasets for downstream multimodal model training.
- Documented dataset statistics, annotation sources, and reproducible setup.

## Project Overview

Scientific papers rely heavily on figures, but figure quality varies across clarity, relevance, informativeness, and structure. This project builds a data pipeline that collects scientific papers, extracts figures and textual context, supports human annotation, and prepares model-ready multimodal data.

The data workflow supports a downstream model that evaluates figure quality using:

- Figure image
- Caption text
- Citing paragraphs
- Nearby context
- Paper metadata
- Paper abstract

## Pipeline

```text
OpenReview metadata
    -> PDF download
    -> figure extraction
    -> caption/context alignment
    -> annotation web tool
    -> cleaned annotation JSONL
    -> ML-ready train/validation/test splits
```

## Repository Structure

```text
.
├── scripts/                 # Crawling, PDF processing, figure extraction
├── annotation_web/          # Browser-based annotation interface
├── dataset/                 # Dataset preparation and PyTorch-compatible utilities
├── data_samples/            # Synthetic public examples
├── docs/                    # Schema and dataset reports
└── assets/screenshots/      # Public screenshots
```

## Dataset Scale

The private working dataset is not included in this repository. The pipeline documentation records the following project-scale outputs:

| Metric | Value |
|---|---:|
| Cleaned ICLR 2024 papers with extracted figures | 2,306 |
| Extracted figure-level records | 10,464 |
| Average figures per paper | 4.5 |
| Human annotation records used in merged labels | 111 |
| Full merged annotation coverage | 10,464 records |

Large binary assets are intentionally excluded. Source PDFs can be re-downloaded from OpenReview/arXiv, and released figure assets should be hosted separately, for example on Hugging Face Datasets.

## Quality Dimensions

Each figure is scored across four dimensions:

| Dimension | Meaning |
|---|---|
| `clarity` | Visual readability and ease of understanding |
| `relevance` | Connection to the paper's main contribution |
| `informativeness` | Amount and usefulness of information conveyed |
| `structure` | Layout organization and visual hierarchy |

## Quick Start

Install dependencies:

```bash
pip install -r requirements.txt
```

Run a small crawl:

```bash
python run_pipeline.py --n-accept 5 --n-reject 5
```

Prepare model-ready data:

```bash
python dataset/prepare_dataset.py \
  --figures_jsonl data_samples/sample_figures.jsonl \
  --papers_jsonl data_samples/sample_papers.jsonl \
  --labels_jsonl data_samples/sample_annotations.jsonl \
  --output_jsonl outputs/merged_samples.jsonl
```

Split the prepared data:

```bash
python dataset/split_dataset.py \
  --input_jsonl outputs/merged_samples.jsonl \
  --output_dir outputs/splits \
  --group_by_paper
```

Run the annotation interface:

```bash
python3 -m http.server 8000
```

Then open:

```text
http://localhost:8000/annotation_web/index.html
```

## Screenshots

### Data Collection Module

![Dataset module](assets/screenshots/dataset.png)

### Model/Data Workflow Module

![Model module](assets/screenshots/model.png)

## Public Data Policy

This repository excludes:

- Raw PDF files
- Downloaded paper corpora
- Full extracted figure image datasets
- Private team reports and assessment files
- Model checkpoints and generated predictions
- Logs, caches, and local machine paths

Only source code, documentation, screenshots, and small synthetic examples are included.

## Resume Summary

Built a reproducible data pipeline for multimodal scientific figure quality assessment, covering OpenReview crawling, PDF processing, figure extraction, annotation tooling, schema design, data cleaning, and ML-ready JSONL dataset generation.

