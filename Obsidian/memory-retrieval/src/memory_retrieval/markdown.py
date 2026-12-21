import bisect
import hashlib
import json
import posixpath
import re
from itertools import pairwise
from pathlib import PurePosixPath
from urllib.parse import unquote

import yaml
from markdown_it import MarkdownIt

WIKILINK = re.compile(r"!?\[\[([^\]\n]+)\]\]")
PARSER = MarkdownIt()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def strings(value):
    if value is None:
        return []
    return [str(item) for item in (value if isinstance(value, list) else [value])]


def classify(path):
    first = PurePosixPath(path).parts[0]
    if first == ".import" or first.startswith(".backup"):
        return "historical"
    if first in {".export", "01-Categorias"} or path == "00-Index/Mapa de Memórias.md":
        return "generated"
    if first == ".agents":
        return "instructions"
    return "canonical"


def parse_note(path, markdown):
    lines = markdown.splitlines(keepends=True)
    frontmatter, body_start = {}, 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() in {"---", "..."}), None)
        if end is None:
            raise ValueError(f"Unclosed frontmatter: {path}")
        frontmatter = yaml.safe_load("".join(lines[1:end])) or {}
        if not isinstance(frontmatter, dict):
            raise ValueError(f"Frontmatter must be a mapping: {path}")
        frontmatter = json.loads(json.dumps(frontmatter, default=str))
        body_start = end + 1
    tokens = PARSER.parse("".join(lines[body_start:]))
    headings, blocks, links, inline_tags = [], [], [], set()
    excluded = set()
    stack = []
    for i, token in enumerate(tokens):
        if token.type in {"fence", "code_block", "html_block"} and token.map:
            excluded.update(range(body_start + token.map[0], body_start + token.map[1]))
        if token.type == "heading_open":
            level = int(token.tag[1:])
            title = tokens[i + 1].content
            stack = [(depth, text) for depth, text in stack if depth < level]
            stack.append((level, title))
            headings.append(
                {
                    "title": title,
                    "level": level,
                    "start": body_start + token.map[0],
                    "end": len(lines),
                    "path": [text for _, text in stack],
                }
            )
    for i, heading in enumerate(headings):
        heading["end"] = next(
            (later["start"] for later in headings[i + 1 :] if later["level"] <= heading["level"]),
            len(lines),
        )
    for i, line in enumerate(lines):
        if i in excluded:
            continue
        visible = line if i < body_start else re.sub(r"(`+).*?\1", "", line)
        for match in WIKILINK.finditer(visible):
            links.append({"raw": match.group(), "source_line": i + 1})
        if i < body_start:
            continue
        inline_tags.update(re.findall(r"(?<![\w/#])#([^\W\d][\w/-]*)", WIKILINK.sub("", visible)))
        block = re.search(r"(?:^|\s)\^([\w-]+)\s*$", visible)
        if block:
            start = i
            while start > body_start and lines[start - 1].strip():
                start -= 1
            blocks.append({"title": block[1], "start": start, "end": i + 1})
    title = str(
        frontmatter.get("title")
        or next((h["title"] for h in headings if h["level"] == 1), PurePosixPath(path).stem)
    )
    tags = {tag.lstrip("#") for tag in strings(frontmatter.get("tags"))}
    return {
        "path": path,
        "folder": str(PurePosixPath(path).parent),
        "title": title,
        "tags": sorted(tags | inline_tags),
        "aliases": strings(frontmatter.get("aliases", frontmatter.get("alias"))),
        "frontmatter": frontmatter,
        "markdown": markdown,
        "classification": classify(path),
        "anchors": {"headings": headings, "blocks": blocks},
        "links": links,
        "body_start": body_start,
    }


def chunk_note(note, tokenizer, budget=96, overlap=16):
    lines = note["markdown"].splitlines(keepends=True)
    headings = note["anchors"]["headings"]
    boundaries = sorted({0, len(lines)} | {h["start"] for h in headings if h["level"] <= 2})
    chunks = []
    for first, last in pairwise(boundaries):
        text = "".join(lines[first:last])
        if not text.strip():
            continue
        heading = next((h for h in reversed(headings) if h["start"] <= first), None)
        heading_path = heading["path"] if heading else []
        context = note["title"] + "\n" + " / ".join(heading_path)
        offsets = tokenizer.encode(context, add_special_tokens=False).offsets
        if len(offsets) > 24:
            context = context[: offsets[24][0]]
        offsets = tokenizer.encode(text, add_special_tokens=False).offsets
        line_offsets = [0]
        for line in lines[first:last]:
            line_offsets.append(line_offsets[-1] + len(line))
        metadata = re.search(r"^\*\*.+?\*\*\s*·[^\n]+", text, re.MULTILINE)
        for index in range(0, len(offsets), budget - overlap):
            start = 0 if index == 0 else offsets[index][0]
            stop_index = min(index + budget, len(offsets))
            stop = offsets[stop_index][0] if stop_index < len(offsets) else len(text)
            content = text[start:stop]
            embedding_text = context + "\n" + content
            chunks.append(
                {
                    "ordinal": len(chunks),
                    "heading_path": heading_path,
                    "anchor": heading["title"] if heading else "",
                    "start_line": first + bisect.bisect_right(line_offsets, start),
                    "end_line": first + bisect.bisect_right(line_offsets, max(start, stop - 1)),
                    "text": content,
                    "embedding_text": embedding_text,
                    "hash": digest(embedding_text.encode()),
                    "memory_metadata": metadata[0] if metadata else None,
                }
            )
            if stop_index == len(offsets):
                break
    return chunks


def resolve_link(notes, source_path, raw):
    match = WIKILINK.fullmatch(raw)
    if not match:
        raise ValueError("Expected an Obsidian wikilink")
    target, _, alias = match[1].partition("|")
    target, _, anchor = unquote(target).partition("#")
    target = target.removesuffix(".md")
    by_path = {note["path"]: note for note in notes}
    candidates = []
    if not target:
        candidates = [by_path[source_path]] if source_path in by_path else []
    else:
        relative = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), target))
        for path in (target.lstrip("/") + ".md", relative + ".md"):
            if path in by_path:
                candidates = [by_path[path]]
                break
        if not candidates and "/" not in target:
            candidates = [
                note
                for note in notes
                if target in {PurePosixPath(note["path"]).stem, note["title"], *note["aliases"]}
            ]
    result = {"target_path": target, "anchor": anchor, "alias": alias}
    if len(candidates) != 1:
        return result | {
            "status": "ambiguous" if candidates else "missing",
            "candidates": [note["path"] for note in candidates],
        }
    note = candidates[0]
    result |= {"path": note["path"], "target_note": note.get("id")}
    lines = note["markdown"].splitlines(keepends=True)
    start, end = 0, len(lines)
    if anchor:
        kind = "blocks" if anchor.startswith("^") else "headings"
        wanted = anchor.lstrip("^").casefold()
        matches = [
            item
            for item in note["anchors"][kind]
            if (
                item["title"].casefold() == wanted
                or "#".join(item.get("path", [])).casefold() == wanted
            )
        ]
        if len(matches) != 1:
            return result | {"status": "ambiguous" if matches else "missing"}
        start, end = matches[0]["start"], matches[0]["end"]
    return result | {
        "status": "resolved",
        "markdown": "".join(lines[start:end]),
        "lines": [start + 1, end],
    }
