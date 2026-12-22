# ML metrics cheat sheet, built with Snakemake

An 8-page 16:9 PDF with 32 machine learning metrics. Each card has the question it
answers, formula, worked example, main use, caveat, scikit-learn call and figure.

## Build

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync --frozen                              # install the exact locked versions
uv run snakemake -n                           # show what would run
uv run snakemake --cores 4                    # write dist/ml-metrics-cheatsheet-en.pdf
uv run snakemake --cores 4 --forceall         # rebuild everything
sha256sum -c dist/*.sha256                    # check the PDF against its checksum
```

`config/config.yaml` sets the editions: `en` (default), `pt`, or both.

## Workflow

| Rule | Output | What it does |
| --- | --- | --- |
| `test` | `build/tests.ok` | Checks values and text limits; the PDF waits for it |
| `values` | `build/{lang}/values.json` | Computes every number from `data/examples.yaml` |
| `texts` | `build/{lang}/content.json` | Fills the card texts with those numbers |
| `figure` | `build/{lang}/figures/{figure}.svg` | Draws one figure per job, in parallel |
| `pdf` | `dist/{name}-{lang}.pdf` | Compiles the pages with Typst |
| `checksum` | `dist/{name}-{lang}.pdf.sha256` | Records the SHA-256 |

Only what depends on a changed file runs again. Logs are in `logs/`.

English texts live in `content/metrics.en.yaml` and are laid over `content/metrics.yaml`
(Portuguese), which also holds the page structure and formulas.

Inter is distributed under the SIL Open Font License 1.1 (`fonts/OFL.txt`).
