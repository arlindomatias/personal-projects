"""Step 1: compute every number and write its printed form.

Usage: values.py LANG OUTPUT
"""
import json
import sys
from pathlib import Path

import common
from common import number
from reference import compute, details, load_examples


def values(lang):
    """Printed text for every scalar, plus raw numbers for the figures."""
    common.LANGUAGE = lang
    ex = load_examples()
    raw = ex["binary"] | details() | {k: v[0] for k, v in compute().items()}
    scalars = {k: v for k, v in raw.items() if isinstance(v, (int, float))}
    text = {k: number(v) for k, v in scalars.items()}
    text |= {f"{k}_{d}": number(float(v), d) for k, v in scalars.items() for d in (0, 1, 3)}
    text["mape_pct"] = number(raw["mape"] * 100, 1)
    return text | {"raw": raw, "ex": ex}


if __name__ == "__main__":
    lang, output = sys.argv[1:]
    Path(output).write_text(json.dumps(values(lang), ensure_ascii=False), encoding="utf-8")
