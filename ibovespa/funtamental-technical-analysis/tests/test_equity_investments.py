from __future__ import annotations

import pandas as pd
import pytest

from engine.adapter import MarketSnapshot, build_dcf_input_from_parquet
from engine.dcf import run_dcf

ACCOUNTS = {
    "3.01": 1000.0, "3.05": 50.0, "3.04.06": -150.0, "1.01.01": 100.0, "2.01.04": 0.0, "2.02.01": 300.0,
    "1.02.02": 500.0, "1.02.02.02": 200.0,
}


def test_affiliates_leave_ebit_and_enter_the_equity_bridge(tmp_path) -> None:
    path = tmp_path / "cvm.parquet"
    pd.DataFrame([{
        "source": "CVM_DFP", "entity_id": "1", "account_code": code, "account_name": code, "form": "DFP",
        "period_end": "2025-12-31", "value": value, "currency": "BRL",
    } for code, value in ACCOUNTS.items()]).to_parquet(path)
    inp, audit = build_dcf_input_from_parquet(
        parquet_path=path, entity_id="1", market=MarketSnapshot(entity_id="1", market_cap=1.0, shares=10.0),
        assumptions={"growth_rates": [0.0], "ebit_margin_target": 0.2, "tax_rate": 0.3, "wacc": 0.10,
                     "terminal_growth": 0.0},
    )
    assert inp.ebit_0 == 200.0
    assert inp.investments == 300.0
    assert audit["equity_income_excluded"] == -150.0
    # EV = 200 * 0,7 / 0,10; patrimônio = EV + caixa + participações - dívida
    assert run_dcf(inp)["equity_value"] == pytest.approx(1400.0 + 100.0 + 300.0 - 300.0)
