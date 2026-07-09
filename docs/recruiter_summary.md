# Recruiter Summary

Use this page as a quick reference when adding the project to a resume, portfolio, or LinkedIn profile.

## Project Title

Scientific Figure Quality Data Pipeline

## Role

Data Lead / Data Engineer

## One-Line Summary

Built an end-to-end data pipeline for multimodal scientific figure quality assessment, covering paper crawling, PDF processing, figure extraction, annotation tooling, schema design, data cleaning, and ML-ready JSONL dataset generation.

## Resume Bullet Options

- Led the data workflow for a multimodal scientific figure quality assessment capstone project, from OpenReview paper crawling to ML-ready dataset generation.
- Built a reproducible pipeline to collect paper metadata, download PDFs, extract figures, align captions and citing paragraphs, and export structured JSONL records.
- Designed a browser-based annotation tool for four-dimensional figure quality scoring with rationale fields and evidence spans.
- Prepared cleaned multimodal datasets for downstream model training, including schema design, label merging, path normalization, and train/validation/test splitting.
- Documented dataset statistics and public release constraints while excluding raw PDFs, large binary assets, and private team materials from the public repository.

## LinkedIn / Portfolio Description

This project showcases my data-team contribution to a University of Sydney capstone project on automatic scientific figure quality assessment. I built the data workflow that collects scientific papers, extracts figures and textual context, supports human annotation, and prepares structured multimodal datasets for model training. The public repository is a cleaned portfolio version and excludes private team files, raw PDFs, large datasets, and internal assessment materials.

## Interview Talking Points

- Why the original school GitHub repository cannot be publicly shared.
- How the public repository was cleaned to avoid exposing private or copyrighted assets.
- How the crawler, PDF processor, figure extractor, and annotation tool connect into one pipeline.
- Why JSONL was used for paper-level, figure-level, and annotation-level records.
- How the annotation schema supports multimodal model training.
- What data quality issues appeared, including missing PDFs, figure extraction noise, and local path normalization.

## Recommended GitHub Topics

```text
data-engineering
machine-learning
multimodal-learning
scientific-papers
openreview
annotation-tool
dataset-preparation
python
jsonl
capstone-project
```

## Repository Description

```text
Public portfolio version of my capstone data pipeline for multimodal scientific figure quality assessment.
```

