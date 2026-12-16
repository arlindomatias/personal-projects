# AGENTS.md

Conventions for AI agents (Claude Code, OpenClaw, Codex, Gemini, etc.) working in this repository.

## 1. `Obsidian/agents-memories/` (map of AI agent memories)

An Obsidian vault that works as the user's **unified memory bank**: every AI agent reads it for context about the
user and writes its new durable memories to it, and the user adds information directly. It is git-ignored here (it is
versioned in a separate private repository); these rules are versioned here so any agent can follow them. Memories are
grouped by subject: one **theme note** holds every memory on that subject, whoever wrote it, one section per memory.
A section written by an agent **summarizes** a memory and points to its source; a section written by the user is
itself the source.

### 1.1 Folders

```
agents-memories/
├── 00-Index/Mapa de Memórias.md          # MOC (generated)
├── 00-Index/Divergências entre Agentes.md # conflicts, deleted and skipped memories (maintained by hand)
├── 00-Index/Caixa de Entrada.md          # inbox: free-form notes by the user, turned into sections by an agent
├── 01-Categorias/                         # one note per category (generated)
├── 02-Memorias/                           # theme notes, several memories each
├── .import/                               # original exports from other agents (hidden from Obsidian)
├── .backup-2026-12-16/                    # the vault before the theme restructure (local only)
├── .export/memoria-unificada.md           # generated single-file export for apps without file access
├── .agents/                               # instructions to paste into agents that cannot read the vault
└── build_map.py                           # indexer: regenerates derived fields, categories, MOC, graph colours
```

### 1.2 Theme notes

- **Language:** Portuguese.
- **File names:** Title Case in Portuguese, equal to the `title` (e.g. `Concursos no Brasil.md`). Avoid `/`, `$`, `>`,
  `#`, `|` and other symbols. Names must be unique across the vault.
- **One subject per theme note**; one memory per section. Before creating a theme, check whether an existing one fits.
- **Frontmatter** (YAML). You write `title`, `type: tema`, `created`, `categoria`, `fonte` and the `projeto/` and
  `tema/` tags; `build_map.py` fills in the rest:

  ```yaml
  ---
  title: Concursos no Brasil
  type: tema
  created: 2026-12-16            # date the theme note was created
  atualizado: 2026-12-16         # generated: date of the newest memory
  tags: [memoria, categoria/carreira, tipo/projeto, agente/claude, agente/muse, tema/concursos]
  related: ["[[Trajetória e Formação]]", "[[Carreira]]", "[[Mapa de Memórias]]"]   # generated
  categoria: "[[Carreira]]"
  agentes: [Claude, Muse]        # generated: agents with a memory in the note
  modelo: [Claude Opus 5.5, Muse Spark 1.3]   # generated: models that wrote its sections
  memorias: 9                    # generated
  fonte:                         # every source file of the memories in the note; append yours
  - ~/MEMORY.md
  - ~/.claude/projects/<project>/memory/<file>.md
  ---
  ```

  There are **no `modelo/` tags**: the model is shown next to each memory in the body.
- **Body:**
  1. `# <title>`
  2. Callout `> [!note] Resumo` with one or two sentences about the theme.
  3. `## Memórias nesta nota`: generated list of the sections, with agent, model and date.
  4. One section per memory, newest first (the script reorders them):

     ```markdown
     ## <memory title>

     **<Agent> · <Model>** · <YYYY-MM-DD> · tipo: <type>

     > [!note] Resumo
     > One or two sentences.

     **Fato:** … **Por quê:** (when known) … **Como aplicar:** (when applicable) …

     **Origem:** agent, source path and date.

     **Relacionadas:** [[#Other memory in this note]] · [[Other Theme#Memory title|Memory title]]
     ```

     The metadata line must be the first line of the section and match that format exactly: `build_map.py` reads
     it. `<Agent>` is the tool (`Claude Code`, `OpenClaw`, `ChatGPT`, `Claude` for the claude.ai app, `Muse`);
     `<Model>` is the AI model that wrote the section (`Claude Opus 5.5`, `GPT-6`, `Muse Spark 1.3`); `<type>` is
     one of the `tipo/` values. Memory titles are unique within the note; subheadings inside a section start at `###`.
     A section written by the user has no model: `**Usuário** · <YYYY-MM-DD> · tipo: <type>`.
  5. `## Relacionadas`: generated links to the linked themes, the category and `[[Mapa de Memórias]]`.

### 1.3 Tags

| Prefix | Meaning | Values in use |
|---|---|---|
| `memoria` | every theme note | — |
| `categoria/` | category (drives the graph colour); one per note, matching `categoria` | `convencoes`, `ambiente`, `pesquisa`, `carreira`, `ferramentas`, `perfil` |
| `tipo/` | kinds of memory in the note (generated) | `usuario`, `feedback`, `projeto`, `referencia`, `ferramenta`, `registro`, `perfil`, `impressao`, `ambiente` |
| `agente/` | who wrote the memories (generated) | `claude-code`, `openclaw`, `chatgpt`, `claude` (claude.ai app), `muse`, `usuario` |
| `projeto/` | repository or project | e.g. `bulk-rna-seq`, `brazil-exposome`, `job-hunter` |
| `tema/` | topic | e.g. `layout`, `relatorios`, `concursos` |

- Tag values are lowercase, hyphenated, without accents or spaces.
- Reuse existing tags; create a new one only when none fits.

### 1.4 Categories and graph colours

| Category | Tag | Colour |
|---|---|---|
| Mapa de Memórias (MOC) | `moc` | `#F4C430` yellow |
| Convenções Gerais | `categoria/convencoes` | `#4E79A7` blue |
| Ambiente e Execução | `categoria/ambiente` | `#F28E2B` orange |
| Pesquisa e Repositórios | `categoria/pesquisa` | `#59A14F` green |
| Carreira | `categoria/carreira` | `#E15759` red |
| Ferramentas de Agentes | `categoria/ferramentas` | `#B07AA1` purple |
| Perfil do Usuário | `categoria/perfil` | `#76B7B2` teal |

- Categories are defined in `CATS` in `build_map.py`; the script writes the category notes and the colour groups in
  `.obsidian/graph.json`. Obsidian applies the **first** matching group and only reads `graph.json` at start-up:
  reload the app after running the script while Obsidian is open.

### 1.5 Content rules

- **Fidelity:** never invent facts. Missing information is written as `[a confirmar]`.
- **Inferences** (impressions, patterns) go inside a `> [!info]` or `> [!warning]` callout that says they are the
  agent's inferences, each backed by evidence (a link to the memory it comes from).
- **Do not copy source data** (e.g. large tables): describe it and point to the file in `fonte`.
- Keep the user's private details to what the memory needs; no personal traits outside work without a source.
- Every `[[wikilink]]` must point to an existing note or `#heading` (`build_map.py` checks this).
- **Sections by other models:** do not rewrite their text. Format fixes (links, placeholders) are recorded in a
  `**Integração:**` line at the end of the section; a correction confirmed by the user goes in a callout at the top
  of the section saying who added it and when.
- **Conflicts** (between agents, or between an agent and the user) are never resolved automatically, and no one's
  version wins by default: record them in `00-Index/Divergências entre Agentes.md` (what each side says and what was
  verified), link the sections there and **ask the user** which version holds. Then fix the wrong section (callout
  for another model's section, see above) and mark the row as resolved with the date.
- **Sections by the user** (`**Usuário**`) are edited only at the user's request.

### 1.6 Adding, updating and deleting

1. **New memory:** add a section to the theme note that fits (format in 1.2) and append its source to `fonte`. If no
   theme fits, create a theme note in `02-Memorias/` with the hand-written frontmatter fields, the `# title`, the
   `Resumo` callout and the section.
2. **Run** `python3 build_map.py .` inside the folder. It rewrites the derived frontmatter, the `Memórias nesta nota`
   and `Relacionadas` blocks of every theme, the category notes, the MOC and the graph colours, and fails on a
   malformed metadata line or a broken link. It never changes the text of memory sections.
3. **New category:** add it to `CATS` in `build_map.py` (name, tag, colour, scope) and a row in 1.4 above.
4. **Outdated memory:** delete its section (the user prefers deleting to archiving), remove its source from `fonte`
   if no other section uses it, and list it, with the reason and date, in `Divergências entre Agentes`.
5. **Importing an export from another agent:** bring only memories, as sections of existing or new theme notes. Do
   not add its own `Mapa de Memórias` or category notes. Keep the original export in `.import/<agent>-<date>/`.
6. **Do not import** memories about abandoned or renamed projects or tools, or memories superseded by a newer one from
   another agent: leave them in `.import/` and list them, with the reason, in `Divergências entre Agentes`.

### 1.7 Information from the user (Caixa de Entrada)

- The user writes free-form items in `00-Index/Caixa de Entrada.md`, under `## Itens`. Agents that cannot write to the
  vault (Muse, ChatGPT, Claude app) hand the user lines of the form
  `Caixa de Entrada (<Agent> · <Model> · <YYYY-MM-DD>): <fact>`, which the user pastes there.
- When the user asks to process the inbox, an agent with file access:
  1. turns each item into a section of the theme that fits (or a new theme), keeping the user's wording as far as
     possible; a plain item becomes `**Usuário** · <date> · tipo: <type>`, an item with an agent prefix keeps that
     agent and model; `**Origem:**` says "Caixa de Entrada, transcrito por <model> em <date>";
  2. checks the item against the existing sections; on a conflict, follows the conflict rule in 1.5 and leaves the item
     in the inbox until the user answers;
  3. deletes the processed items from the inbox, runs `build_map.py` and commits.

### 1.8 Using the map as unified memory

- **Reading.** Before work that depends on who the user is (career, CVs, applications, preferences, conventions,
  personal context), read the MOC and the relevant theme notes. Agents without access to the vault get the export
  `.export/memoria-unificada.md`, regenerated by `build_map.py`; the paste-in instructions for them are in `.agents/`.
- **Writing.** When an agent saves a durable memory about the user in its own memory system, it also adds or updates
  the matching section in the map (1.6), runs `build_map.py` and commits in the vault's repository. Agents without
  access to the vault hand the user an inbox line instead (1.7).
- **Own memory first.** Each agent keeps its own memory files as before; the map mirrors them (`fonte`) and adds what
  only the user or other agents know. Do not copy the whole map into an agent's own memory.

### 1.9 Sources indexed so far

| Agent | Where its memories live |
|---|---|
| Claude Code | `~/.claude/projects/<project>/memory/*.md` (index in `MEMORY.md`) |
| OpenClaw (job-hunter) | `~/.openclaw/workspace-job-hunter/MEMORY.md`, `USER.md` and `memory/` (`dreaming/` and `.dreams/` are not indexed) |
| ChatGPT | ChatGPT context memory (no local file); sections written by GPT-6, original export in `.import/chatgpt-2026-12-16/` |
| Muse (Mewtwo) | Muse agent files (`~/MEMORY.md`, `~/USER.md`, `~/IDENTITY.md` in its own environment); sections written by Muse Spark 1.3, original export in `.import/muse-2026-12-16/` |
| User | `00-Index/Caixa de Entrada.md` and sections marked `**Usuário**` (the vault itself is the source) |
| Claude (claude.ai app) | Claude app memory (no local file; `/areas/…` paths are inside the app's memory); sections written by Claude Opus 5.5, original export in `.import/claude-app-2026-12-16/` |
