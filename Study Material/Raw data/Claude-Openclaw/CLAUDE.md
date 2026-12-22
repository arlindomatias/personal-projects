# CLAUDE.md

This file guides Claude Code when working on this repository.

## Project overview

This repository contains the manuscript of a technical book about using **Claude Code** in software and research projects.

- **Book language:** Brazilian Portuguese (pt-BR). All manuscript text must be written in pt-BR.
- **Repository language:** English for code, comments, scripts, commit messages, README and this file.
- **Audience:** developers, researchers and technical professionals who know basic programming and Git, but have little or no experience with AI coding agents.
- **Goal:** take the reader from a first Claude Code session (Part I) to complex, multi-service, team-scale projects (Part II).

## Book structure

The book has two parts and 32 chapters. Chapter titles below are the canonical working titles (pt-BR). Do not rename, reorder, merge or split chapters without explicit approval from the author.

### Parte I — Claude Code em projetos

Focus: Claude Code on its own, in small and medium projects. External integrations (MCP, CI/CD, cloud) belong to Part II — only mention them briefly with a forward reference.

**Bloco A — Fundamentos**

| # | Title | Scope |
|---|-------|-------|
| 01 | O que é o Claude Code e como ele trabalha | Agent vs. chat; read–plan–act–verify loop; strengths, limits, the human's role |
| 02 | Instalação, ambientes e primeira sessão | Terminal, IDE, web and desktop; authentication; anatomy of a session; first guided example |
| 03 | A arte de pedir: escrevendo boas instruções | Context, specificity, examples; vague vs. precise requests; iterating on results |
| 04 | Memória do projeto: o CLAUDE.md | What to include; memory hierarchy (global, project, subfolder); keeping it up to date |

**Bloco B — O ciclo de desenvolvimento**

| # | Title | Scope |
|---|-------|-------|
| 05 | Explorando e entendendo uma base de código | Mapping architecture, tracing flows, generating onboarding docs |
| 06 | Planejar antes de codar | Plan mode, task breakdown, to-do lists, approving or correcting plans |
| 07 | Escrevendo, editando e refatorando código | Small incremental changes, reviewing diffs, safe refactoring |
| 08 | Depuração com o Claude Code | Logs and stack traces, reproduction, hypotheses, root cause |
| 09 | Testes e verificação | TDD with the agent, test generation, always running the code, distrusting tests tuned to pass |
| 10 | Git e versionamento | Commits, branches, conflicts, pull requests, code review |

**Bloco C — Controle e produtividade**

| # | Title | Scope |
|---|-------|-------|
| 11 | Permissões, segurança e boas práticas | Permission modes, dangerous commands, secrets and `.env`, calibrating trust |
| 12 | Gerenciando contexto, sessões e custo | Context window, `/clear`, `/compact`, resuming sessions, long tasks |
| 13 | Personalizando o Claude Code | Settings, custom slash commands, hooks, skills |

**Fechamento da Parte I**

| # | Title | Scope |
|---|-------|-------|
| 14 | Projeto guiado do início ao fim | Integrative chapter: the running example from idea to published repository (README, tests, basic CI) |

### Parte II — Claude Code e outros serviços em projetos complexos

Focus: Claude Code connected to external services, working in parallel, running unattended and embedded in team workflows.

**Bloco D — Conectando o Claude Code ao mundo**

| # | Title | Scope |
|---|-------|-------|
| 15 | Arquitetura de projetos complexos com agentes | Multiple repos, services, teams and environments; who does what; control points |
| 16 | MCP: o protocolo que conecta tudo | What MCP is; installing and configuring servers; ready-made vs. custom; least privilege |
| 17 | Construindo seu próprio servidor MCP | Exposing internal APIs, databases or lab tools; tool design and descriptions; testing |
| 18 | Bancos de dados e dados em escala | Queries, migrations, modeling; read vs. write environments; protecting production; large data without blowing the context |
| 19 | Navegador, APIs e documentação externa | Browser automation for UI tests and legitimate scraping; third-party APIs; up-to-date docs |

**Bloco E — Escala e paralelismo**

| # | Title | Scope |
|---|-------|-------|
| 20 | Subagentes e divisão de trabalho | When to delegate; specialized subagents (reviewer, tester, researcher); avoiding conflicts |
| 21 | Trabalho em paralelo com worktrees e múltiplas sessões | Isolated branches, session orchestration, merging results |
| 22 | Monorepos, multi-repos e bases de código legadas | Context in huge projects, per-module CLAUDE.md, incremental migration |

**Bloco F — Automação e produção**

| # | Title | Scope |
|---|-------|-------|
| 23 | Modo headless e Claude Code em scripts | Non-interactive runs, structured output, Makefile/shell/data pipelines |
| 24 | Integração com GitHub e CI/CD | PR review, issue triage, fixing builds, GitHub Actions, approval rules |
| 25 | Containers, nuvem e infraestrutura como código | Docker, Terraform, cloud deploy (AWS, GCP, Azure), ephemeral environments, credentials |
| 26 | Agent SDK: construindo seus próprios agentes | When to go beyond Claude Code; architecture, tools, memory, evaluation |
| 27 | Tarefas agendadas e agentes de longa duração | Recurring routines, resuming work, notifications |

**Bloco G — Equipes e governança**

| # | Title | Scope |
|---|-------|-------|
| 28 | Claude Code em equipe | Shared conventions, organization skills and commands, onboarding, mandatory human review |
| 29 | Segurança, privacidade e conformidade | Sensitive data, prompt injection from external sources, action auditing, policies, LGPD, clinical and research data |
| 30 | Custos, métricas e avaliação de resultados | Token usage, real productivity, recognizing when the agent hurts more than it helps |

**Fechamento da Parte II**

| # | Title | Scope |
|---|-------|-------|
| 31 | Estudo de caso integrador | The Part I running example grows into a full system: database, custom MCP server, CI/CD, cloud deploy, subagents, scheduled routines |
| 32 | O futuro do desenvolvimento com agentes | Trends, current limits, the changing role of developers and researchers |

## Running example

A single example project evolves throughout the book. It is introduced in Chapter 02, grows across Part I, is completed in Chapter 14 and is extended into a complex system in Chapter 31.

- The example project lives in `example-project/`, with one Git tag per chapter (e.g. `ch05-end`) so readers can check out the state at any point.
- The project type is a **data analysis pipeline** (decided by the author on 2026-11-11). The per-chapter evolution is proposed in `notes/outline.md`; dataset and domain details still need the author's approval.
- **Language priority (author's preference):** use Bash whenever possible; use Python when Bash is not adequate; use R only if necessary. This applies to the example project, `scripts/` and code samples in the manuscript.
- Every chapter that touches the example must state the starting tag and the ending tag.

## Repository layout

```
.
├── CLAUDE.md
├── README.md
├── manuscript/
│   ├── 00-front-matter/        # preface, how to read this book
│   ├── part-1/
│   │   ├── ch01-o-que-e-claude-code.md
│   │   └── ...
│   ├── part-2/
│   │   ├── ch15-arquitetura-projetos-complexos.md
│   │   └── ...
│   └── appendices/             # version-specific commands and references
├── example-project/            # running example (tagged per chapter)
├── figures/                    # diagrams and screenshots, named chNN-description.ext
├── notes/                      # research notes, outlines, drafts not for publication
└── scripts/                    # build, lint and check scripts
```

File naming: `chNN-short-slug.md`, two-digit chapter number, lowercase, hyphens, no accents in file names.

## Chapter template

Every chapter file follows this structure (headings in pt-BR):

```markdown
# Capítulo NN — <Título>

> **Objetivos do capítulo:** 3–5 bullets with what the reader will be able to do.
> **Pré-requisitos:** previous chapters or knowledge required.
> **Projeto de exemplo:** starting tag → ending tag (if applicable).

## Introdução
## <Sections with content>
## Exercícios
## Resumo
## Para saber mais
```

## Writing conventions

- **Tone:** clear, practical, didactic; second person ("você"). Avoid hype and marketing language.
- **Principles before commands:** separate durable concepts from version-specific details. Commands, flags and UI details that change often go in boxed notes or in `manuscript/appendices/`, so they can be updated without rewriting chapters.
- **Show, don't just tell:** each core idea needs a concrete example — a prompt, a session excerpt or a diff.
- **Prompts and session excerpts:** use fenced code blocks. Show prompts in pt-BR unless demonstrating something language-specific.
- **Code:** code, identifiers and code comments in English.
- **Technical terms:** keep established English terms (prompt, commit, branch, pull request, hook, worktree) in italics on first use, with a short pt-BR explanation.
- **Cross-references:** use the form "(ver Capítulo NN)". Part I may only forward-reference Part II briefly.
- **Callout boxes:** use `> **Dica:**`, `> **Atenção:**` and `> **Na prática:**`.
- **Length target:** 4,000–7,000 words per chapter; integrative chapters (14, 31) may be longer.

## Accuracy rules

- Claude Code changes fast. Never state a command, flag, setting name or feature from memory as fact. Verify it against official documentation (docs.claude.com) or by running it, and record the verification date in `notes/verification-log.md`.
- Mark anything unverified with `<!-- TODO: verify -->` instead of guessing.
- Every command shown in the manuscript must have been run successfully, or be clearly labeled as illustrative.
- Do not invent statistics, benchmarks, quotes or references.

## Workflow

- Before drafting a chapter, propose an outline of its sections and wait for the author's approval.
- Work on one chapter per branch: `chapter/NN-short-slug`.
- Track progress in `notes/status.md` (chapter, status: `outline` / `draft` / `review` / `final`, last update).
- Never delete or overwrite approved text without explicit instruction; propose changes as diffs.
- Commit messages in English, imperative mood, prefixed by scope, e.g. `ch07: add refactoring example`, `example: tag ch05-end`.

## Out of scope

- Do not change the book structure, chapter titles or running-example choice without approval.
- Do not add external publishing or build tooling without discussing it first (the build toolchain is still to be decided).
