from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.calibrate_assumptions import (
    SECTOR_OF,
    SECTORS,
    apply_debt_aliases,
    blume_beta,
    calibrate,
    credit_spread,
    cvm_goodwill,
    fill_goodwill,
    growth_path,
    interest_coverage,
    net_debt_weight,
    wacc_grid,
    weekly_returns,
    yearly_growth,
    yearly_ratios,
)

BASE = {
    "3.01": 1000.0, "3.05": 200.0, "2.03": 600.0, "2.01.04": 100.0, "2.02.01": 300.0,
    "1.01.01": 100.0, "1.01.02": 50.0, "1.02.02": 190.0, "1.02.02.02": 40.0, "goodwill": 200.0,
}


def test_operating_capital_excludes_cash_stakes_and_goodwill() -> None:
    assert yearly_ratios(BASE) == (pytest.approx(0.2), pytest.approx(2.0))


def test_median_ignores_missing_years_and_non_positive_capital() -> None:
    weak = {**BASE, "3.05": -500.0, "2.03": -600.0}
    better = {**BASE, "3.05": 300.0}
    assert calibrate([{}, weak, BASE, better]) == {"ebit_margin_target": 0.2, "sales_to_capital": 2.0}


def test_blume_beta_recovers_known_beta_and_needs_history() -> None:
    dates = pd.date_range("2024-01-05", periods=104, freq="W-FRI")
    market = pd.Series(np.random.default_rng(0).normal(0, 0.03, 104), index=dates)
    assert blume_beta(1.6 * market, market) == pytest.approx(1.4)
    with pytest.raises(ValueError):
        blume_beta(market.tail(20), market)


def test_weekly_returns_join_former_ticker() -> None:
    dates = pd.date_range("2025-10-20", "2025-11-21", freq="B")
    prices = pd.DataFrame({
        "date": dates, "ticker": ["ELET3" if d < pd.Timestamp("2025-11-10") else "AXIA3" for d in dates],
        "spec": "ON", "open": 10.0, "high": 10.0, "low": 10.0, "close": 10.0, "dist": 1,
    })
    assert len(weekly_returns(prices, "AXIA3")) == 4


def test_net_debt_weight_and_wacc_grid() -> None:
    # Dívida líquida = 400 - 150 = 250
    assert net_debt_weight({**BASE, "2.03.09": 50.0}, 700.0) == 0.25
    assert net_debt_weight({**BASE, "1.01.01": 900.0}, 700.0) == 0.0
    grid = wacc_grid({
        "risk_free_rate": 0.125, "beta": 1.0, "equity_risk_premium": 0.055,
        "cost_of_debt_pre_tax": 0.135, "tax_rate": 0.34, "debt_weight": 0.2,
    })
    assert grid == [0.14, 0.15, 0.16, 0.17, 0.18]


def test_interest_coverage_falls_back_to_net_result() -> None:
    assert interest_coverage({"3.05": 300.0, "3.06.02": -100.0, "3.06": -50.0}) == 3.0
    assert interest_coverage({"3.05": 300.0, "3.06.02": 0.0, "3.06": -50.0}) == 6.0
    assert interest_coverage({"3.05": 300.0, "3.06": 50.0}) is None


def test_credit_spread_scales_coverage_by_rate_ratio() -> None:
    history = [{"3.05": ebit, "3.06.02": -100.0} for ebit in (50.0, 120.0, 400.0)]
    assert credit_spread(history, 1.0) == 0.0885
    assert credit_spread(history, 0.39) == 0.0089
    assert credit_spread([{"3.05": -10.0, "3.06.02": -100.0}], 0.4) == 0.19
    assert credit_spread([{}], 0.4) == 0.0040


def test_debt_aliases_replace_standard_accounts() -> None:
    accounts = {"2.01.04": 0.0, "2.02.01": 0.0, "2.01.05.02.05": 30.0, "2.02.02.02.07": 70.0}
    aliases = {"short_term_debt": ["2.01.05.02.05"], "long_term_debt": ["2.02.02.02.07"]}
    moved = apply_debt_aliases(accounts, aliases)
    assert (moved["2.01.04"], moved["2.02.01"]) == (30.0, 70.0)
    assert apply_debt_aliases(BASE, {"da": ["6.01"]}) == BASE


def test_yearly_growth_skips_years_without_revenue() -> None:
    history = [{}, {"3.01": 100.0}, {"3.01": 110.0}, {"3.01": 99.0}]
    assert yearly_growth(history) == pytest.approx([0.10, -0.10])


def test_growth_path_ends_at_terminal_growth() -> None:
    assert growth_path(0.125, 0.045, 5) == [0.125, 0.105, 0.085, 0.065, 0.045]


def test_every_dcf_config_has_one_sector() -> None:
    configs = [json.loads(p.read_text(encoding="utf-8")) for p in Path("configs").glob("*.json")]
    assert {c["ticker"] for c in configs if c.get("model", "dcf") == "dcf"} == set(SECTOR_OF)
    assert sum(len(t.split()) for t in SECTORS.values()) == len(SECTOR_OF)


def test_cvm_goodwill_does_not_double_count_children() -> None:
    accounts = pd.DataFrame({
        "account_code": ["1.02.04", "1.02.04.01.03", "1.02.04.02", "1.02.04.02.01"],
        "account_name": ["Intangível", "Ágio", "Goodwill", "Ágio na aquisição"],
        "value": [500.0, 30.0, 200.0, 200.0],
    })
    assert cvm_goodwill(accounts) == 230.0


def test_fill_goodwill_uses_nearest_year_share_and_keeps_cvm_values() -> None:
    history = [{"1.02.04": 50.0, "goodwill": 0.0}, {"1.02.04": 100.0, "goodwill": 0.0}, {"1.02.04": 80.0, "goodwill": 0.0}]
    fill_goodwill(history, {2024: 40.0, 2025: 60.0}, 2023)
    assert [a["goodwill"] for a in history] == [20.0, 40.0, 60.0]
    reported = [{"1.02.04": 100.0, "goodwill": 10.0}]
    fill_goodwill(reported, {2025: 90.0}, 2025)
    assert reported[0]["goodwill"] == 10.0


def test_turnover_keeps_goodwill_when_capital_without_it_is_negative() -> None:
    assert calibrate([{**BASE, "goodwill": 900.0}])["sales_to_capital"] == pytest.approx(1.43)


def test_equity_income_is_out_of_margin_and_coverage() -> None:
    with_loss = {**BASE, "3.05": 50.0, "3.04.06": -150.0, "3.06.02": -100.0}
    assert yearly_ratios(with_loss)[0] == pytest.approx(0.2)
    assert interest_coverage(with_loss) == 2.0
