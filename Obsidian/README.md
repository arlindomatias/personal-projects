# Obsidian

Obsidian vaults with personal notes.

| Path | Contents |
|---|---|
| [`second-brain/`](second-brain) | Study, research and career references (bioinformatics, data science, jobs, readings, paper ideas) |
| `agents-memories/` | Map of memories written by AI agents (Claude Code, OpenClaw, ChatGPT, claude.ai, Muse). Local only: git-ignored; conventions in [`AGENTS.md`](AGENTS.md) |
| [`scripts/bib_to_md.py`](scripts/bib_to_md.py) | Builds `second-brain/Papers.md` (one table row per reference) from the Mendeley export `second-brain/mendeley.bib` |

## Updating the paper database

Export the Mendeley library as BibTeX over `second-brain/mendeley.bib`, then run:

```bash
python3 scripts/bib_to_md.py second-brain/mendeley.bib second-brain/Papers.md
```

`Papers.md` is generated: do not edit it by hand. Only the Python standard library is needed.
