from __future__ import annotations

from dataclasses import replace

import pytest

from engine.dcf import DcfInput
from engine.reverse_dcf import fair_value, implied_margin, implied_turnover, implied_wacc
from scripts.reverse_dcf import classify

BASE = DcfInput(
    revenue_0=1000.0, ebit_0=150.0, cash=50.0, debt=300.0, shares=100.0, growth_rates=[0.10, 0.08, 0.05],
    ebit_margin_target=0.20, tax_rate=0.34, sales_to_capital=2.0, wacc=0.13, terminal_growth=0.045,
    minority_interest=20.0, wacc_spreads=[0.02, 0.01, 0.01], cost_of_equity=0.18, years_to_price=0.9,
)


@pytest.mark.parametrize(("field", "solve", "value"), [
    ("ebit_margin_target", implied_margin, 0.31),
    ("sales_to_capital", implied_turnover, 3.7),
    ("wacc", implied_wacc, 0.105),
])
def test_solvers_recover_the_input_behind_a_price(field, solve, value) -> None:
    price = fair_value(replace(BASE, **{field: value}))
    assert solve(BASE, price) == pytest.approx(value, abs=1e-6)


def test_unreachable_prices_return_none() -> None:
    assert implied_turnover(BASE, 1e6) is None
    assert implied_wacc(BASE, 1e6) is None


def test_classify_uses_target_and_best_margin() -> None:
    assert [classify(m, 0.10, 0.20) for m in (0.08, 0.15, 0.25, 0.40)] == [
        "preço abaixo do modelo", "margem já atingida", "acima do recorde", "muito acima do recorde",
    ]
