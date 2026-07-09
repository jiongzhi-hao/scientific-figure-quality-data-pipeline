# Annotation Protocol

The annotation task scores each scientific figure across four dimensions using the figure image and its textual context.

## Dimensions

| Dimension | Question |
|---|---|
| `clarity` | Is the figure visually clear and easy to read? |
| `relevance` | Is the figure central to the paper's main contribution? |
| `informativeness` | Does the figure contain useful and sufficient information? |
| `structure` | Is the layout organized with a clear visual hierarchy? |

## Score Scale

Scores use a 1-5 integer scale:

| Score | Meaning |
|---:|---|
| 1 | Very poor |
| 2 | Weak |
| 3 | Acceptable |
| 4 | Good |
| 5 | Excellent |

## Required Annotation Fields

Each annotation should include:

- Four dimension scores.
- A short rationale for each score.
- At least one evidence span from the caption or citing paragraph.
- Annotator ID or annotation source.

## Evidence

Evidence spans help connect the score to the paper text. Supported evidence sources:

- `caption`
- `paragraph`
- `nearby_context`

## Export Format

The annotation web tool exports JSONL, one record per figure. See `docs/data_schema.md` for the public schema.

