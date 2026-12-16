#!/usr/bin/env python3
"""Convert a BibTeX export (e.g. Mendeley) into a single Obsidian Markdown note listing every
reference as one row of a table (year, title, authors, journal, DOI/PubMed links, keywords).

Usage: python3 bib_to_md.py <file.bib> <output.md>
"""
import html
import re
import sys
from pathlib import Path

HEADER = """---
tags:
  - study
---
[[Pesquisa Geral]]
[[Ideias para publicações solo]]
[[Leituras]]

---
# Papers

Banco de referências exportado do Mendeley (`mendeley.bib`). Gerado por
`scripts/bib_to_md.py`: não edite à mão, reexporte o `.bib` e rode o script de novo.

{n} referências ({years}). Ordenadas por ano (mais recentes primeiro) e primeiro autor.

| Ano | Título | Autores | Revista | Links | Palavras-chave |
|---|---|---|---|---|---|
"""


def parse_bib(text):
    """Return a list of (type, key, fields) with brace-aware value parsing."""
    entries = []
    for m in re.finditer(r"@(\w+)\s*\{([^,\s]*)\s*,", text):
        etype, key, pos = m.group(1).lower(), m.group(2), m.end()
        fields, depth = {}, 1
        while depth > 0 and pos < len(text):
            fm = re.compile(r"\s*(\w[\w-]*)\s*=\s*").match(text, pos)
            if not fm:
                # end of entry (closing brace) or stray characters
                nxt = text.find("}", pos)
                if nxt == -1 or text[pos:nxt].strip(" \t\r\n,"):
                    break
                pos, depth = nxt + 1, 0
                continue
            name, pos = fm.group(1).lower(), fm.end()
            if text[pos] == "{":
                d, start = 0, pos
                while True:
                    c = text[pos]
                    if c == "\\":
                        pos += 2
                        continue
                    d += c == "{"
                    d -= c == "}"
                    pos += 1
                    if d == 0:
                        break
                value = text[start + 1:pos - 1]
            elif text[pos] == '"':
                end = text.index('"', pos + 1)
                value, pos = text[pos + 1:end], end + 1
            else:
                vm = re.compile(r"[^,}\s]+").match(text, pos)
                value, pos = vm.group(0), vm.end()
            fields[name] = clean(value)
            pos = re.compile(r"\s*,?").match(text, pos).end()
        entries.append((etype, key, fields))
    return entries


def clean(value):
    value = value.replace("\\textbackslash", "\\")
    value = re.sub(r"\\([&%$#_{}])", r"\1", value)
    value = value.replace("\\-", "")
    value = re.sub(r"(?<!\\)[{}]", "", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def cell(text):
    return text.replace("|", "\\|")


def authors(raw):
    names = [n for n in re.split(r"\s+and\s+", raw) if n]
    if not names:
        return ""
    first = names[0]
    return first + (" et al." if len(names) > 2 else f" & {names[1]}" if len(names) == 2 else "")


def row(f):
    links = []
    if f.get("doi"):
        links.append(f"[DOI](https://doi.org/{f['doi']})")
    if f.get("pmid"):
        links.append(f"[PubMed](https://pubmed.ncbi.nlm.nih.gov/{f['pmid']}/)")
    if f.get("url") and not f.get("doi"):
        links.append(f"[Link]({f['url']})")
    source = f.get("journal") or f.get("booktitle") or f.get("publisher") or ""
    keywords = ", ".join(k for k in re.split(r"\s*[,;]\s*", f.get("keywords", "")) if k)
    cols = [f.get("year", ""), f.get("title", ""), authors(f.get("author", "")), source,
            " ".join(links), keywords]
    return "| " + " | ".join(cell(c) for c in cols) + " |"


def sort_key(f):
    year = f.get("year", "")
    first = re.split(r"\s+and\s+", f.get("author", ""))[0].split()
    surname = first[-1].lower() if first else ""
    return (-int(year) if year.isdigit() else 1, surname, f.get("title", "").lower())


def main(bib_path, out_path):
    entries = [f for _, _, f in parse_bib(Path(bib_path).read_text(encoding="utf-8"))]
    entries.sort(key=sort_key)
    years = sorted(int(f["year"]) for f in entries if f.get("year", "").isdigit())
    span = f"{years[0]}–{years[-1]}" if years else "sem ano"
    text = HEADER.replace("{n}", str(len(entries))).replace("{years}", span)
    text += "\n".join(row(f) for f in entries) + "\n"
    Path(out_path).write_text(text, encoding="utf-8")
    print(f"{len(entries)} references -> {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
