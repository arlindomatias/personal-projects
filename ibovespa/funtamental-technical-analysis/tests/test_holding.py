from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from engine.holding import closing_prices, evaluate_holding_guardrails, run_sum_of_parts, sensitivity_listed_price

HOLDING = {
    "balance_date": "2026-09-30",
    "listed": [{"ticker": "SUB3", "shares": 50.0}],
    "book_items": [{"name": "Caixa", "value": 100.0}, {"name": "Dívida", "value": -300.0}],
}


def test_sum_of_parts_adds_stakes_at_market_and_the_rest_at_book() -> None:
    out = run_sum_of_parts(HOLDING, {"SUB3": 10.0}, shares=20.0)
    assert out["listed_value"] == 500.0
    assert out["book_value_net"] == -200.0
    assert out["fair_value_per_share"] == 15.0
    assert sum(p["value_per_share"] for p in out["parts"]) == pytest.approx(15.0)
    # Com a dívida fixa, uma queda de 20% nas controladas tira 1/3 do valor
    assert sensitivity_listed_price(out, 20.0, [-0.2])["fair_value_per_share"].tolist() == [10.0]


def test_closing_prices_use_the_exact_date_or_fail(tmp_path: Path) -> None:
    path = tmp_path / "b3_cotahist_2026.parquet"
    pd.DataFrame({
        "date": pd.to_datetime(["2026-12-21", "2026-12-22"]), "ticker": "SUB3", "close": [9.0, 10.0],
    }).to_parquet(path)
    assert closing_prices(["SUB3"], "2026-12-22", [path]) == {"SUB3": 10.0}
    with pytest.raises(ValueError, match="Sem preço"):
        closing_prices(["SUB3"], "2026-12-20", [path])


def test_guardrails_always_warn_and_block_a_negative_value() -> None:
    assert evaluate_holding_guardrails(5.0)["can_publish_memo"]
    assert evaluate_holding_guardrails(5.0)["warning_count"] == 1
    assert not evaluate_holding_guardrails(-1.0)["can_publish_memo"]


@pytest.mark.parametrize("ticker", ["csan3", "goau4"])
def test_holding_configs_cite_every_number(ticker: str) -> None:
    holding = json.loads(Path(f"configs/{ticker}.json").read_text(encoding="utf-8"))["holding"]
    sources = [s for stake in holding["listed"] for s in stake["sources"]] + holding["book_items"]
    assert all(s["doc"] in holding["documents"] and s["page"] > 0 and s["quote"] for s in sources)
