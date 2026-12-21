import pytest

from memory_retrieval.ingest import scan
from memory_retrieval.markdown import chunk_note, classify, parse_note, resolve_link


def test_metadata_links_and_code():
    note = parse_note(
        "folder/A.md",
        """---
title: Alpha
aliases: [First]
tags: [memory]
related: ["[[B]]"]
created: 2026-01-01
---
# Alpha
## First memory
Text [[B#Heading|Label]] #topic/code.
`[[Not a link]]`
```markdown
## Not a heading
[[Not a link either]]
```
""",
    )
    assert note["frontmatter"]["created"] == "2026-01-01"
    assert note["tags"] == ["memory", "topic/code"]
    assert [link["raw"] for link in note["links"]] == ["[[B]]", "[[B#Heading|Label]]"]
    assert [h["title"] for h in note["anchors"]["headings"]] == ["Alpha", "First memory"]
    assert note["links"][1]["source_line"] == 10


def test_chunks_preserve_sections_and_complete_text(embedder):
    first = " ".join(f"word{i}" for i in range(350))
    note = parse_note("A.md", f"# A\n## One\n{first}\n## Two\nsecond memory [[A#One]]\n")
    chunks = chunk_note(note, embedder.tokenizer)
    one = [chunk for chunk in chunks if chunk["anchor"] == "One"]
    assert len(one) > 1
    assert all("second memory" not in chunk["text"] for chunk in one)
    assert all(f"word{i}" in "".join(c["text"] for c in one) for i in range(350))
    assert all(len(embedder.tokenizer.encode(c["embedding_text"]).ids) <= 128 for c in chunks)
    assert all(c["start_line"] <= c["end_line"] for c in chunks)
    assert chunks[-1]["start_line"] == 4


def test_link_resolution():
    a = parse_note("folder/A.md", "# A\n## Memory\nA paragraph.\n\nBlock text. ^block\n")
    b = parse_note("folder/B.md", "---\naliases: [Other]\n---\n# B\n")
    duplicate = parse_note("elsewhere/B.md", "# B\n")
    assert resolve_link([a], a["path"], "[[#Memory]]")["markdown"].startswith("## Memory")
    assert resolve_link([a], a["path"], "[[#^block]]")["markdown"] == "Block text. ^block\n"
    assert resolve_link([a, b], a["path"], "[[Other]]")["path"] == b["path"]
    assert resolve_link([a, b, duplicate], a["path"], "[[B]]")["path"] == b["path"]
    assert resolve_link([b, duplicate], "X.md", "[[B]]")["status"] == "ambiguous"
    assert resolve_link([a], a["path"], "[[A#Absent]]")["status"] == "missing"
    assert resolve_link([a], a["path"], "[[../outside]]")["status"] == "missing"


def test_scanner_includes_hidden_markdown_and_inventories_binary(tmp_path):
    (tmp_path / ".import").mkdir()
    (tmp_path / ".import" / "old.md").write_text("# Original\n")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "private.md").write_text("excluded")
    (tmp_path / "asset.bin").write_bytes(b"\x00\xff")
    (tmp_path / "external.md").symlink_to(tmp_path / ".import" / "old.md")
    result = scan(tmp_path)
    assert {row["path"] for row in result} == {".import/old.md", "asset.bin"}
    assert next(row for row in result if row["path"] == "asset.bin")["markdown"] is None


def test_malformed_frontmatter_fails():
    with pytest.raises(ValueError, match="Unclosed"):
        parse_note("bad.md", "---\ntitle: unfinished\n")


def test_handwritten_index_notes_are_canonical():
    assert classify("00-Index/Caixa de Entrada.md") == "canonical"
    assert classify("00-Index/Divergências entre Agentes.md") == "canonical"
    assert classify("00-Index/Mapa de Memórias.md") == "generated"
    assert classify(".import/agent/memory.md") == "historical"
