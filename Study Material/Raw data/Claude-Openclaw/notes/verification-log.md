# Verification log

Every command, flag, setting name or feature cited in the manuscript must be verified
against the official documentation (docs.claude.com) or by running it.

| Date (YYYY-MM-DD) | Item | Chapter(s) | Source / method | Claude Code version | Result |
|-------------------|------|------------|-----------------|---------------------|--------|
| 2026-11-11 | Definition of Claude Code; surfaces (terminal, IDE extensions VS Code/JetBrains, desktop, web) | 01, 02 | https://code.claude.com/docs/en/overview | n/a (docs) | Verified |
| 2026-11-11 | Agentic loop: three phases "gather context, take action, verify results"; model + tools; "agentic harness" | 01 | https://code.claude.com/docs/en/how-claude-code-works | n/a (docs) | Verified |
| 2026-11-11 | Five built-in tool categories: file operations, search, execution, web, code intelligence | 01 | https://code.claude.com/docs/en/how-claude-code-works | n/a (docs) | Verified (category level only; tool names not checked) |
| 2026-11-11 | Context window contents; auto-compaction; new session = fresh context | 01, 12 | https://code.claude.com/docs/en/how-claude-code-works | n/a (docs) | Verified |
| 2026-11-11 | Checkpoints: file edits snapshotted; separate from git; remote actions not covered | 01, 11 | https://code.claude.com/docs/en/how-claude-code-works | n/a (docs) | Verified |
| 2026-11-11 | Permission modes (Auto, Manual, Accept edits, Plan), cycled with Shift+Tab; Esc interrupts | 01, 06, 11 | https://code.claude.com/docs/en/how-claude-code-works | n/a (docs) | Verified (volatile: keep in boxes/appendix) |
| 2026-11-11 | System requirements; Windows native vs WSL; Git for Windows needed for the Bash tool | 02 | https://code.claude.com/docs/en/setup | n/a (docs) | Verified |
| 2026-11-11 | Native install commands (install.sh, install.ps1); other methods; native auto-update; npm needs Node 22+ | 02, App. A | https://code.claude.com/docs/en/setup | n/a (docs) | Verified (install not re-run: Claude Code already installed) |
| 2026-11-11 | `claude --version` prints "2.1.322 (Claude Code)"; `claude doctor --help` exists | 02 | Ran locally | 2.1.322 | Verified |
| 2026-11-11 | `-c/--continue`, `-r/--resume`, `-p/--print` flags | 02 | `claude --help`, ran locally | 2.1.322 | Verified |
| 2026-11-11 | Auth options and plans (Pro/Max/Ultra/Team/Enterprise/Console; free plan excluded; 3rd-party providers); browser login on first run; `c` copies URL; `/login`, `/logout`; credential storage | 02 | https://code.claude.com/docs/en/authentication, /setup | n/a (docs) | Verified (volatile) |
| 2026-11-11 | Session start shows version, model, cwd; `/help`, `/clear`, `/resume`, `/exit`, Ctrl+D twice | 02 | https://code.claude.com/docs/en/quickstart | n/a (docs) | Verified |
| 2026-11-11 | Surfaces: VS Code extension bundles CLI; JetBrains plugin requires CLI; desktop includes Claude Code; web runs in cloud and needs GitHub | 02 | /vs-code, /jetbrains, /desktop-quickstart, /web-quickstart | n/a (docs) | Verified |
| 2026-11-11 | Troubleshooting: PATH (`~/.local/bin`), 403, TLS, wrong shell, OAuth | 02 | https://code.claude.com/docs/en/troubleshoot-install | n/a (docs) | Verified |
| 2026-11-11 | First-run folder trust prompt | 02 | — | — | NOT verified (TODO in ch02) |
| 2026-11-11 | Example: summary.sh outputs, grep checks, git init sequence | 02 | Ran locally on data snapshot | bash 5.3.9, mawk 1.3.4 | Verified |
| 2026-11-11 | World Bank Terms of Use for Datasets (CC BY 4.0, attribution format, no endorsement) | 02 | https://www.worldbank.org/ext/en/legal/terms-conditions/datasets | n/a | Read (page shows "Last Updated: Mar 23, 2018" and placeholder intro text) |
