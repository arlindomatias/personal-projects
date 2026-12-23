from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from engine.bank_valuation import (
    BankValuationInput,
    build_bank_input_from_parquet,
    evaluate_bank_guardrails,
    run_bank_valuation,
    sensitivity_ke_vs_roe,
)


def _write_bank_fixture(path: Path) -> None:
    df = pd.DataFrame([
        {"source": "CVM_DFP", "entity_id": "001023", "statement": "BPP", "account_code": "2.07.01", "period_end": "2025-12-31", "form": "DFP", "value": 100_000_000_000.0, "currency": "BRL"},
        {"source": "CVM_DFP", "entity_id": "001023", "statement": "BPP", "account_code": "2.02.01", "period_end": "2025-12-31", "form": "DFP", "value": 900_000_000_000.0, "currency": "BRL"},
        {"source": "CVM_DFP", "entity_id": "001023", "statement": "DRE", "account_code": "3.11.01", "period_end": "2025-12-31", "form": "DFP", "value": 15_000_000_000.0, "currency": "BRL"},
        {"source": "CVM_DFP", "entity_id": "001023", "statement": "DFC_MI", "account_code": "6.03.04", "period_end": "2025-12-31", "form": "DFP", "value": -6_000_000_000.0, "currency": "BRL"},
    ])
    df.to_parquet(path, index=False)


def test_justified_pb_and_ddm_math(tmp_path: Path) -> None:
    pq = tmp_path / "bank.parquet"
    _write_bank_fixture(pq)

    assumptions = {
        "risk_free_rate": 0.12,
        "beta": 1.0,
        "equity_risk_premium": 0.05,
        "sustainable_roe": 0.15,
        "terminal_growth": 0.05,
        "growth_rates": [0.05, 0.05],
    }
    inp, audit = build_bank_input_from_parquet(pq, "001023", shares=5_000_000_000.0, assumptions=assumptions)
    assert audit["book_equity_account"] == "2.07.01"
    assert audit["net_income_account"] == "3.11.01"
    assert inp.dividends_paid_0 == pytest.approx(6_000_000_000.0)

    out = run_bank_valuation(inp, primary_method="justified_pb")
    # P/VP justo = (0.15 - 0.05) / (0.17 - 0.05) = 0.10 / 0.12 = 0.8333...
    assert out["justified_pb"] == pytest.approx(0.10 / 0.12)
    assert out["bvps"] == pytest.approx(20.0)
    assert out["pb_fair_value_per_share"] == pytest.approx(20.0 * (0.10 / 0.12))
    # DDM com crescimento constante g = 5% e D0 = 6e9 -> D1 / (Ke - g) = 6.3e9 / 0.12 = 52.5e9
    assert out["ddm_equity_value"] == pytest.approx(52_500_000_000.0)
    assert out["ddm_fair_value_per_share"] == pytest.approx(10.5)


def test_bank_rejects_ke_le_g() -> None:
    inp = BankValuationInput(
        book_equity_0=100.0,
        net_income_0=15.0,
        shares=10.0,
        ke=0.05,
        sustainable_roe=0.15,
        terminal_growth=0.05,
        growth_rates=[0.05],
    )
    with pytest.raises(ValueError, match="Ke"):
        run_bank_valuation(inp)


def test_sensitivity_and_guardrails_flag_high_roe() -> None:
    inp = BankValuationInput(
        book_equity_0=100.0,
        net_income_0=8.0,
        shares=10.0,
        ke=0.16,
        sustainable_roe=0.16,
        terminal_growth=0.05,
        growth_rates=[0.05],
    )
    mat = sensitivity_ke_vs_roe(inp, ke_grid=[0.04, 0.16], roe_grid=[0.10, 0.16])
    assert np.isnan(mat.iloc[0, 0])  # Ke <= g
    assert mat.iloc[1, 1] == pytest.approx(10.0)  # ROE == Ke -> P/VP = 1.0 -> BVPS

    gr = evaluate_bank_guardrails(
        ke=0.16,
        terminal_growth=0.05,
        observed_roe=0.08,
        sustainable_roe=0.16,
        fair_value_per_share=10.0,
        ddm_tv_share=0.75,
        currency="BRL",
    )
    codes = {a["code"] for a in gr["alerts"]}
    assert "SUSTAINABLE_ROE_ABOVE_OBSERVED" in codes
    assert "DDM_TV_SHARE_HIGH" in codes
    assert gr["can_publish_memo"] is True
