"""Step 2: fill the card texts with the computed values.

Usage: texts.py LANG VALUES OUTPUT
"""
import json
import sys
from pathlib import Path

import yaml

from common import ROOT


def fill(node, v):
    if isinstance(node, dict):
        return {k: fill(x, v) for k, x in node.items()}
    if isinstance(node, list):
        return [fill(x, v) for x in node]
    return node.format(**v) if isinstance(node, str) else node


def translated(data, en):
    """Lay the English texts over the Portuguese structure."""
    data["ui"] = en["ui"]
    for box, new in zip(data["guide"]["boxes"], en["guide"].pop("boxes"), strict=True):
        for row, when in zip(box["rows"], new.pop("when"), strict=True):
            row["when"] = when
        box |= new
    for ref, text in zip(data["summary"]["references"], en["summary"].pop("references"), strict=True):
        ref["text"] = text
    data["guide"] |= en["guide"]
    data["summary"] |= en["summary"]
    for page in data["pages"]:
        new = en["pages"][page["number"]]
        if "panel" in page:
            page["panel"] |= new.pop("panel")
        page |= new
        for card in page["cards"]:
            card |= {"range": en["ranges"][card["range"]]} | en["cards"][card["id"]]
    return data


def read(name):
    return yaml.safe_load((ROOT / "content" / name).read_text(encoding="utf-8"))


def content(lang, values):
    data = read("metrics.yaml")
    if lang == "en":
        data = translated(data, read("metrics.en.yaml"))
    return fill(data, values)


if __name__ == "__main__":
    lang, values, output = sys.argv[1:]
    data = content(lang, json.loads(Path(values).read_text(encoding="utf-8")))
    Path(output).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
