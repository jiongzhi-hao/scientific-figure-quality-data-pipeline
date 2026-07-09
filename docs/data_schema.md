# Data Schema

This document describes the public schema used by the data pipeline. The sample files in `data_samples/` are synthetic and safe to share.

## papers.jsonl

One JSON record per paper.

```json
{
  "paper_id": "ICLR_2024_DEMO001",
  "venue": "ICLR",
  "year": 2024,
  "title": "Demo Paper Title",
  "abstract": "Short abstract text.",
  "forum_id": "demo_forum_id",
  "arxiv_id": "2401.00001",
  "pdf_path": "data/raw/ICLR/2024/demo/paper.pdf",
  "pdf_downloaded": true,
  "decision": "Accept",
  "avg_rating": 7.0,
  "ratings": [7, 7, 7],
  "reviews": []
}
```

## figures.jsonl

One JSON record per extracted figure.

```json
{
  "paper_id": "ICLR_2024_DEMO001",
  "figure_id": "fig_01",
  "figure_image_path": "figures/ICLR_2024_DEMO001/fig_01.png",
  "figure_type": "architecture_diagram",
  "caption_text": "Figure 1: Overview of the proposed model.",
  "citing_paragraphs": ["As shown in Figure 1, the model combines text and image streams."],
  "section_title": "Method",
  "nearby_context": ["We first encode the scientific figure and its surrounding text."]
}
```

## annotations.jsonl

One JSON record per annotated figure.

```json
{
  "paper_id": "ICLR_2024_DEMO001",
  "figure_id": "fig_01",
  "annotator_id": "human_demo",
  "annotation_source": "human",
  "scores": {
    "clarity": {"score": 4, "rationale": "Labels and flow are easy to follow."},
    "relevance": {"score": 5, "rationale": "The figure summarizes the main method."},
    "informativeness": {"score": 4, "rationale": "It contains the core components and their relationships."},
    "structure": {"score": 4, "rationale": "The layout has a clear left-to-right hierarchy."}
  },
  "evidence": [
    {
      "source": "caption",
      "text": "Overview of the proposed model."
    }
  ]
}
```

## Prepared Training Record

`dataset/prepare_dataset.py` joins paper metadata, figure records, and annotation labels into a model-ready JSONL file.

Important fields:

- `paper_id`
- `paper_title`
- `year`
- `venue`
- `decision`
- `avg_rating`
- `abstract`
- `figure_id`
- `figure_image_path`
- `figure_type`
- `caption_text`
- `citing_paragraphs`
- `section_title`
- `nearby_context`
- `scores`
- `label_source`

