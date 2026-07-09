# Annotation HTML Tool (Based on Current Annotation Policy)

This folder provides a ready-to-use local annotation page aligned with the current annotation requirements:

- 4-dimension scoring (`clarity / faithfulness / alignment / argument_support`, integers 1–5)
- Rationale text for each dimension
- At least 1 text evidence span (`caption` or `paragraph`)
- Export to JSONL with field structure matching the annotation guidelines

## File Structure

- `index.html`: Page entry point
- `style.css`: Page styles
- `app.js`: Business logic (load, annotate, save, export)

## Usage

1. Start a local static server from the project root (recommended to avoid browser local file restrictions):

```bash
python3 -m http.server 8000
```

2. Open in browser:

```
http://localhost:8000/annotation_web/index.html
```

3. Steps on the page:
- Enter your annotator ID
- Load `data/processed/figures.jsonl`
- Annotate entries one by one and save
- Export JSONL when done

## Export Format

Each exported line is a JSON object with the following structure:

```json
{
  "figure_id": "fig_01",
  "paper_id": "ICLR2024_xxx",
  "annotator": "annotator_A",
  "dimension_scores": {
    "clarity": 4,
    "faithfulness": 5,
    "alignment": 4,
    "argument_support": 3
  },
  "dimension_rationales": {
    "clarity": "...",
    "faithfulness": "...",
    "alignment": "...",
    "argument_support": "..."
  },
  "text_evidence_spans": [
    {
      "text": "...",
      "source": "caption"
    }
  ]
}
```

## Notes

- The page uses `localStorage` to cache progress and prevent data loss on page refresh.
- You can import a previous annotation JSONL to continue from where you left off.
- If `citing_paragraphs` is empty, the page will prompt you to handle the `alignment` score according to the guidelines.
