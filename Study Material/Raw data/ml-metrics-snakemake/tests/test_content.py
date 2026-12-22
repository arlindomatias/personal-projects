import pytest

import figures
from texts import content, read
from values import values

LIMITS = {"name": 26, "aliases": 28, "range": 12, "question": 60, "formula": 100,
          "worked": 100, "use": 110, "caution": 100, "code": 48}
DATA = {lang: content(lang, values(lang)) for lang in ("pt", "en")}
CARDS = {lang: [c for p in d["pages"] for c in p["cards"]] for lang, d in DATA.items()}
IDS = [c["id"] for c in CARDS["pt"]]


@pytest.mark.parametrize("lang,card", [(k, c) for k, v in CARDS.items() for c in v],
                         ids=lambda x: x if isinstance(x, str) else x["id"])
def test_card(lang, card):
    assert card.keys() - {"separate"} == LIMITS.keys() | {"id"}
    for field, limit in LIMITS.items():
        assert 0 < len(card[field]) <= limit, f"{field}: {len(card[field])} > {limit}"
    assert hasattr(figures, card["id"])


def test_32_unique_metrics():
    assert len(IDS) == len(set(IDS)) == 32


def test_grid_is_full():
    for page in DATA["pt"]["pages"]:
        assert len(page["cards"]) + ("panel" in page) == 6


def test_guide_reaches_every_metric():
    linked = {i for b in DATA["pt"]["guide"]["boxes"] for r in b["rows"] for i in r["ids"]}
    assert set(IDS) <= linked <= set(IDS) | {"averaging_panel"}


def test_english_covers_every_card():
    en = read("metrics.en.yaml")["cards"]
    assert en.keys() == set(IDS)
    for card in en.values():
        assert {"name", "aliases", "question", "use", "caution"} <= card.keys()


def test_english_has_no_portuguese_left():
    def walk(node):
        if isinstance(node, dict):
            for x in node.values():
                yield from walk(x)
        elif isinstance(node, list):
            for x in node:
                yield from walk(x)
        elif isinstance(node, str):
            yield node

    for text in walk(DATA["en"]):
        assert not set(text.lower()) & set("ãõçáéíóúâêô"), text
