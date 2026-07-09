# annotations_merged.jsonl — Dataset Documentation

## Overview

`annotations_merged.jsonl` is a unified annotation file covering all **10,464** figures in `data_v1`. Each record contains full figure metadata and four-dimensional quality scores.

---

## Sources & Priority

| Source | `annotation_source` value | Count | Description |
|--------|---------------------------|-------|-------------|
| Human annotations v2 | `v2_human` | 111 | Hand-labelled scores from `filtered_annotations_v2_cleaned.jsonl` — highest priority |
| Ridge regression model | `ridge_model_v1` | 10,353 | Model-predicted scores from `model/predictions_data_v1.jsonl` — fallback |
| **Total** | | **10,464** | Full coverage of `data_v1/figures.jsonl`, no records missing |

> **Note**: The GPT-4o-mini annotation batch has been submitted (see `model/gpt_batch_id.txt`) but results have not been exported yet. Once exported, the 1,000 `ridge_model_v1` records that overlap with `model/gpt_selected_figures.jsonl` can be replaced with `annotation_source = gpt_4o_mini` entries for higher quality.

---

## Field Reference

| Field | Type | Description |
|-------|------|-------------|
| `paper_id` | string | Unique paper identifier |
| `paper_title` | string | Paper title |
| `figure_id` | string | Unique figure identifier |
| `figure_image_path` | string | Path to the figure image file |
| `figure_type` | string | Figure type (`architecture_diagram` / `qualitative_example` / `other`) |
| `caption_text` | string | Figure caption text |
| `citing_paragraphs` | list[string] | Paragraphs in the paper that cite this figure |
| `section_title` | string | Title of the section containing the figure |
| `nearby_context` | list[string] | Nearby contextual paragraphs |
| `annotator_id` | string | Annotator ID (username for human; `ridge_model_v1` for model) |
| `annotation_source` | string | Source of annotation: `v2_human` or `ridge_model_v1` |
| `scores` | object | Four-dimensional quality scores (see below) |
| `evidence` | list | Evidence spans from human annotation (empty list for model annotations) |

### scores Schema

```json
{
  "clarity":         {"score": 1-5, "rationale": "one-sentence explanation"},
  "relevance":       {"score": 1-5, "rationale": "one-sentence explanation"},
  "informativeness": {"score": 1-5, "rationale": "one-sentence explanation"},
  "structure":       {"score": 1-5, "rationale": "one-sentence explanation"}
}
```

| Dimension | Meaning |
|-----------|---------|
| `clarity` | How clearly the figure communicates its content (visual design, label readability) |
| `relevance` | How central the figure is to the paper's core contribution |
| `informativeness` | Density and usefulness of the information conveyed |
| `structure` | Quality of layout organisation and visual hierarchy |

> Human annotations (`v2_human`) include non-empty `rationale` text. Model predictions (`ridge_model_v1`) have empty `rationale` strings.

---

## Score Distributions (all 10,464 records)

| Dimension | Mean | 1 | 2 | 3 | 4 | 5 |
|-----------|------|---|---|---|---|---|
| clarity | 3.01 | 2 | 19 | 10366 | 58 | 19 |
| relevance | 3.88 | 10 | 0 | 1321 | 9041 | 92 |
| informativeness | 3.30 | 11 | 20 | 7244 | 3176 | 13 |
| structure | 3.61 | 2 | 2 | 4035 | 6409 | 16 |

---

## Related Files

| File | Description |
|------|-------------|
| `data_v1/figures.jsonl` | Raw figure data (no annotations), 10,464 records |
| `filtered_annotations_v2_cleaned.jsonl` | Human annotations v2, 111 records |
| `filtered_annotations_v1_cleaned.jsonl` | Human annotations v1, 117 records (not included in this merge) |
| `model/predictions_data_v1.jsonl` | Model-predicted scores, 10,464 records |
| `model/gpt_selected_figures.jsonl` | 1,000 figures selected for GPT annotation (results pending export) |
| `model/scorer.pkl` | Trained Ridge regression scoring model |
| `model/gpt_batch_id.txt` | OpenAI Batch API batch_id for pending GPT annotations |
