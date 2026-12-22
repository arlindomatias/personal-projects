"""Helpers shared by every step."""
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGE = "pt"  # set by texts.py and figures.py; only changes how numbers are printed


def number(x, digits=2):
    """Half rounded up. Portuguese: 1.000 and 0,63. English: 1,000 and 0.63."""
    if isinstance(x, int):
        text = f"{x:,}"
    else:
        step = Decimal(1).scaleb(-digits)
        text = f"{Decimal(str(round(x, 10))).quantize(step, ROUND_HALF_UP):,}"
    return text if LANGUAGE == "en" else text.translate(str.maketrans(",.", ".,"))
