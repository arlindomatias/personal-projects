# AGENTS.md

Conventions for AI agents (Claude Code, OpenClaw, Codex, Gemini, etc.) working in this repository.

## 1. `Obsidian/agents-memories/` (map of AI agent memories)

An Obsidian vault that indexes the memories AI agents keep about the user. It is git-ignored: these rules are versioned
here so any agent can follow them. Each note **summarizes** a memory and points to its source file, which stays the
authoritative version.

### 1.1 Folders

```
agents-memories/
├── 00-Index/Mapa de Memórias.md   # MOC: index of everything
├── 01-Categorias/                 # one note per category
├── 02-Memorias/                   # one note per active memory
├── 03-Arquivo/                    # outdated memories (kept for history)
├── .import/                       # original exports from other agents (hidden from Obsidian)
└── build_map.py                   # generator of the notes written by Claude Opus 5.5
```

### 1.2 Notes

- **Language:** Portuguese.
- **File names:** Title Case in Portuguese, equal to the `title` (e.g. `Refatorações em Etapas.md`). Avoid `/`, `$`,
  `>` and other symbols. Names must be unique across the vault.
- **One memory per note**, with a single purpose and no duplication between notes.
- **Frontmatter** (YAML, all fields required for memory notes):

  ```yaml
  ---
  title: Refatorações em Etapas
  type: memoria                 # moc | categoria | memoria
  created: 2026-11-14           # date of the memory (for synthesized notes: date written)
  tags: [memoria, tipo/feedback, agente/claude-code, modelo/claude-opus-5-5, categoria/convencoes, projeto/bulk-rna-seq, tema/refatoracao]
  related: ["[[Padrão de Pastas dos Repositórios]]", "[[Convenções Gerais]]", "[[Mapa de Memórias]]"]
  categoria: "[[Convenções Gerais]]"
  agente: Claude Code           # tool the memory came from
  modelo: Claude Opus 5.5       # AI model that wrote this note
  tipo_memoria: feedback
  fonte: "~/.claude/projects/<project>/memory/<file>.md"   # or a list of sources
  ---
  ```

  Category and MOC notes need `title`, `type`, `created`, `tags`, `related` and `modelo`.
- **Body** of a memory note:
  1. `# <title>`
  2. Callout `> [!note] Resumo` with one or two sentences (`> [!warning]` for archived notes).
  3. `**Fato:**`, `**Por quê:**` (when the reason is known), `**Como aplicar:**` (when applicable). Profile notes may
     use lists and tables instead.
  4. `**Origem:**` agent, source path and date.
  5. `**Relacionadas:**` wikilinks, always including the category and `[[Mapa de Memórias]]`.

### 1.3 Tags

| Prefix | Meaning | Values in use |
|---|---|---|
| `memoria` | every memory note | — |
| `tipo/` | kind of memory | `usuario`, `feedback`, `projeto`, `referencia`, `ferramenta`, `registro`, `perfil`, `impressao`, `ambiente` |
| `agente/` | tool the memory came from | `claude-code`, `openclaw`, `chatgpt`, `claude` (claude.ai app), `muse` |
| `modelo/` | AI model that **wrote the note** | `claude-opus-5-5`, `gpt-6`, `muse-spark-1-3` |
| `categoria/` | category (drives the graph colour) | `convencoes`, `ambiente`, `repositorios`, `regras-projeto`, `ferramentas`, `perfil` |
| `projeto/` | repository or project | e.g. `bulk-rna-seq`, `brazil-exposome`, `job-hunter` |
| `tema/` | topic | e.g. `layout`, `relatorios`, `concursos` |
| `status/` | state | `desatualizada` (archived notes) |

- Tag values are lowercase, hyphenated, without accents or spaces (`modelo/gemini-2-5-pro`, `modelo/gpt-5`).
- **Every agent adding notes must tag them with its own model** (`modelo/<model>`) and set the `modelo` property.
- Reuse existing tags; create a new one only when none fits.

### 1.4 Categories and graph colours

| Category | Tag | Colour |
|---|---|---|
| Mapa de Memórias (MOC) | `moc` | `#F4C430` yellow |
| Convenções Gerais | `categoria/convencoes` | `#4E79A7` blue |
| Ambiente e Execução | `categoria/ambiente` | `#F28E2B` orange |
| Repositórios de Bioinformática | `categoria/repositorios` | `#59A14F` green |
| Regras por Projeto | `categoria/regras-projeto` | `#E15759` red |
| Ferramentas de Agentes | `categoria/ferramentas` | `#B07AA1` purple |
| Perfil do Usuário | `categoria/perfil` | `#76B7B2` teal |
| Arquivo (outdated) | `status/desatualizada` | `#9E9E9E` grey |

- Colour groups live in `agents-memories/.obsidian/graph.json` (`colorGroups`, one `tag:#…` query each). Obsidian applies
  the **first** matching group, so `status/desatualizada` and `moc` come first. A group by `tag:#modelo/<model>` must
  be placed above the category groups to take effect.
- Obsidian only reads `graph.json` at start-up: reload the app after editing it while Obsidian is open.

### 1.5 Content rules

- **Fidelity:** never invent facts. Missing information is written as `[a confirmar]`.
- **Inferences** (impressions, patterns) go inside a `> [!info]` or `> [!warning]` callout that says they are the
  agent's inferences, each backed by evidence (a wikilink to the memory it comes from).
- **Do not copy source data** (e.g. large tables): describe it and point to the file in `fonte`.
- Keep the user's private details to what the memory needs; no personal traits outside work without a source.
- Every `[[wikilink]]` must point to an existing note.
- **One category tag per note**, the one matching the `categoria` property (the graph colours by the first match).
- **Conflicts between agents** are not resolved by rewriting the other agent's note: record them in
  `00-Index/Divergências entre Agentes.md` (what each agent says and what was verified) and link both notes there.

### 1.6 Adding, updating and archiving

1. Create the note in `02-Memorias/` following 1.2 and 1.3, with its `categoria/` tag and your `modelo/` tag.
2. Add it to its category note (`## Memórias` list) and to `00-Index/Mapa de Memórias.md`: the index table,
   the tag index and, if recent, `## Memórias recentes`.
3. A new category needs a note in `01-Categorias/`, a `categoria/` tag, a colour group in `graph.json` and a row in
   the MOC's `## Categorias` and `## Cores no gráfico` sections.
4. A memory that no longer holds moves to `03-Arquivo/`, gets `status/desatualizada` and a note on why it was archived
   (date, what changed); it stays listed under `## Arquivo` in the MOC.
5. `build_map.py` (run inside the folder: `python3 build_map.py .`) rewrites the notes written by Claude Opus 5.5,
   the category notes, the MOC, `Divergências entre Agentes` and the colour groups. Notes by other models in
   `02-Memorias/` and `03-Arquivo/` (any title not in the script's own list, even if written by the same model) are **not** rewritten: they are read and indexed automatically (category, MOC
   table, tag index), as long as their frontmatter follows 1.2.
6. **Importing an export from another agent:** bring only memory notes. Do not add its own `Mapa de Memórias` or
   category notes (names must be unique in the vault). Keep the original export in `.import/<agent>-<date>/`. When
   another model fixes the format of an imported note (tags, placeholders, links), it records that in an
   `integracao` property and leaves the content unchanged; an archived note gets a `> [!warning]` callout saying who
   archived it, when and why.
7. **Do not import** notes about abandoned or renamed projects or tools, or notes superseded by a newer memory from
   another agent: leave them in `.import/` and list them, with the reason, in `Divergências entre Agentes`. Notes that
   become outdated later are deleted (the user prefers deleting to archiving) and listed in the same note.

### 1.7 Sources indexed so far

| Agent | Where its memories live |
|---|---|
| Claude Code | `~/.claude/projects/<project>/memory/*.md` (index in `MEMORY.md`) |
| OpenClaw (job-hunter) | `~/.openclaw/workspace-job-hunter/MEMORY.md`, `USER.md` and `memory/` (`dreaming/` and `.dreams/` are not indexed) |
| ChatGPT | ChatGPT context memory (no local file); notes written by GPT-6, original export in `.import/chatgpt-2026-12-16/` |
| Muse (Mewtwo) | Muse agent files (`~/MEMORY.md`, `~/USER.md`, `~/IDENTITY.md` in its own environment); notes written by Muse Spark 1.3, original export in `.import/muse-2026-12-16/` |
| Claude (claude.ai app) | Claude app memory (no local file; `/areas/…` paths are inside the app's memory); notes written by Claude Opus 5.5, original export in `.import/claude-app-2026-12-16/` |
