from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from engine.dcf import DcfInput, run_dcf, wacc_by_term
from ingestion.yield_curve import forward_rates, latest_rates, nominal_curve, rate_at, terminal_rate

ASSUMPTIONS = {
    "growth_rates": [0.05, 0.05], "beta": 1.0, "equity_risk_premium": 0.05, "tax_rate": 0.3, "debt_weight": 0.5,
    "credit_spread": 0.02, "risk_free_curve": [0.14, 0.13], "risk_free_terminal": 0.10,
}


def test_forward_rates_compound_back_to_spot() -> None:
    spot = pd.Series([0.10, 0.12], index=[1.0, 2.0])
    f1, f2 = forward_rates(spot, 2)
    assert f1 == pytest.approx(0.10)
    assert (1 + f1) * (1 + f2) == pytest.approx(1.12 ** 2, abs=1e-4)


def test_rate_at_interpolates_and_holds_ends() -> None:
    spot = pd.Series([0.10, 0.12], index=[1.0, 3.0])
    assert [rate_at(spot, t) for t in (0.5, 1.0, 2.0, 9.0)] == pytest.approx([0.10, 0.10, 0.11, 0.12])


def test_latest_rates_uses_last_date_and_kind_only() -> None:
    bonds = pd.DataFrame({
        "Tipo Titulo": ["Tesouro Prefixado", "Tesouro Prefixado", "Tesouro IPCA+"],
        "Data Vencimento": pd.to_datetime(["2028-01-01"] * 3),
        "Data Base": pd.to_datetime(["2026-01-01", "2027-01-01", "2027-01-01"]),
        "Taxa Compra Manha": [10.0, 13.0, 7.0],
    })
    assert latest_rates(bonds, "Tesouro Prefixado").tolist() == [0.13]


def test_terminal_rate_compounds_real_rate_and_inflation() -> None:
    assert terminal_rate(pd.Series([0.08, 0.07], index=[5.0, 24.0]), 0.04) == 0.1128


def test_wacc_by_term_moves_ke_and_kd_with_the_curve() -> None:
    terminal, spreads = wacc_by_term(ASSUMPTIONS)
    assert terminal == pytest.approx(0.5 * 0.15 + 0.5 * 0.12 * 0.7)
    assert spreads == pytest.approx([0.04 * 0.85, 0.03 * 0.85])
    with pytest.raises(ValueError):
        wacc_by_term({**ASSUMPTIONS, "risk_free_curve": [0.14]})


def test_dcf_discounts_each_year_at_its_own_wacc() -> None:
    flat = DcfInput(
        revenue_0=100.0, ebit_0=20.0, cash=0.0, debt=0.0, shares=1.0, growth_rates=[0.0, 0.0],
        ebit_margin_target=0.2, tax_rate=0.0, sales_to_capital=2.0, wacc=0.10, terminal_growth=0.0,
    )
    assert run_dcf(flat)["ev"] == pytest.approx(200.0)
    curved = run_dcf(replace(flat, wacc_spreads=[0.10, 0.05]))
    assert curved["ev"] == pytest.approx(20 / 1.2 + 20 / (1.2 * 1.15) + 200 / (1.2 * 1.15))


def test_equity_rolls_forward_to_the_price_date() -> None:
    base = DcfInput(
        revenue_0=100.0, ebit_0=20.0, cash=0.0, debt=80.0, shares=1.0, growth_rates=[0.0, 0.0],
        ebit_margin_target=0.2, tax_rate=0.0, sales_to_capital=2.0, wacc=0.10, terminal_growth=0.0,
    )
    rolled = run_dcf(replace(base, cost_of_equity=0.21, years_to_price=0.5))
    assert run_dcf(base)["fair_value_per_share"] == pytest.approx(120.0)
    assert rolled["fair_value_per_share"] == pytest.approx(120.0 * 1.1)
    assert (rolled["ev"], rolled["equity_value_at_balance_date"]) == pytest.approx((200.0, 120.0))


def test_nominal_curve_uses_coupon_bonds_only_beyond_zero_coupon_terms() -> None:
    zero = pd.Series([0.13, 0.14], index=[1.0, 5.0])
    coupon = pd.Series([0.50, 0.15], index=[3.0, 10.0])
    assert nominal_curve(zero, coupon).to_dict() == {1.0: 0.13, 5.0: 0.14, 10.0: 0.15}


def test_margin_reaches_target_in_five_years_on_longer_horizons() -> None:
    base = DcfInput(
        revenue_0=100.0, ebit_0=10.0, cash=0.0, debt=0.0, shares=1.0, growth_rates=[0.0] * 5,
        ebit_margin_target=0.2, tax_rate=0.0, sales_to_capital=2.0, wacc=0.10, terminal_growth=0.0,
    )
    longer = replace(base, growth_rates=[0.0] * 10)
    assert run_dcf(longer)["ev"] == pytest.approx(run_dcf(base)["ev"])


def test_terminal_value_ignores_historical_return_on_capital() -> None:
    base = DcfInput(
        revenue_0=100.0, ebit_0=20.0, cash=0.0, debt=0.0, shares=1.0, growth_rates=[0.04],
        ebit_margin_target=0.2, tax_rate=0.25, sales_to_capital=2.0, wacc=0.10, terminal_growth=0.04,
    )
    nopat = 104.0 * 0.2 * 0.75
    for turnover in (0.2, 2.0, 20.0):
        out = run_dcf(replace(base, sales_to_capital=turnover))
        assert out["pv_tv"] == pytest.approx(nopat * 1.04 / 0.10 / 1.10)
