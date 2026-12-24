from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from ingestion import filings
from run_valuation import run_pipeline

CONFIGS = Path(__file__).resolve().parent.parent / "configs"


def _rows(accounts: dict[str, float]) -> str:
    return pd.DataFrame([
        {
            "CD_CVM": "000001", "DENOM_CIA": "ACME", "DT_REFER": "2024-12-31", "VERSAO": 1,
            "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "UNIDADE", "MOEDA": "REAL",
            "CD_CONTA": code, "DS_CONTA": code, "VL_CONTA": value,
        }
        for code, value in accounts.items()
    ]).to_csv(sep=";", index=False)


@pytest.fixture
def cvm_zip(monkeypatch: pytest.MonkeyPatch) -> None:
    corporate = {"3.01": 1000.0, "3.05": 200.0, "1.01.01": 100.0, "6.01.01.03": 40.0, "6.01.01.09": 15.0}
    bank = {"2.08": 1000.0, "2.08.09": 100.0, "3.09.01": 180.0, "6.03.07": -90.0}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("dfp_cia_aberta_DRE_con_2024.csv", _rows(bank).encode("latin1"))
        zf.writestr("dfp_cia_aberta_DRE_ind_2024.csv", _rows(corporate).encode("latin1"))

    class Response:
        content = buffer.getvalue()

        def raise_for_status(self) -> None:
            pass

    monkeypatch.setattr(filings.requests, "get", lambda *a, **k: Response())


def _config(tmp_path: Path, **extra) -> dict:
    return {
        "ticker": "AAA3", "source": "CVM", "entity_id": "000001", "year": 2024,
        "processed_dir": str(tmp_path), "output_dir": str(tmp_path / "out"),
        "market": {"market_cap": 1000.0, "shares": 100.0, "current_price": 10.0},
        **extra,
    }


def test_individual_scope_and_da_sum(tmp_path: Path, cvm_zip: None) -> None:
    snapshot = run_pipeline(_config(
        tmp_path,
        statement_scope="ind",
        aliases={"da": ["6.01.01.03", "6.01.01.09"]},
        assumptions={
            "growth_rates": [0.05], "ebit_margin_target": 0.2, "tax_rate": 0.3, "wacc": 0.15, "terminal_growth": 0.04,
        },
    ))
    assert snapshot["parquet_path"].endswith("_ind_normalized.parquet")
    assert snapshot["audit"]["da_ttm"] == 55.0
    codes = [a["code"] for a in snapshot["guardrails"]["alerts"]]
    assert "ASSUMPTIONS_NOT_REVIEWED" not in codes


def test_bank_aliases_deduct_minorities_and_flag_template(tmp_path: Path, cvm_zip: None) -> None:
    snapshot = run_pipeline(_config(
        tmp_path,
        model="bank",
        assumptions_reviewed=False,
        aliases={
            "book_equity": ["2.08"], "minority_interest": ["2.08.09"],
            "net_income": ["3.09.01"], "dividends_paid": ["6.03.07"],
        },
        assumptions={"ke": 0.18, "sustainable_roe": 0.2, "terminal_growth": 0.05},
    ))
    bank = snapshot["bank_valuation"]
    assert bank["book_equity_0"] == 900.0
    assert bank["observed_roe"] == pytest.approx(0.2)
    assert bank["dividend_base_0"] == 90.0
    assert [a["code"] for a in snapshot["guardrails"]["alerts"]] == ["ASSUMPTIONS_NOT_REVIEWED"]
    assert "ASSUMPTIONS_NOT_REVIEWED" in (tmp_path / "out" / "memo_prompt.txt").read_text(encoding="utf-8")


def test_only_the_latest_filing_of_the_year_is_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    december = _rows({"3.01": 1000.0})
    march = _rows({"3.01": 250.0}).replace("2024-12-31", "2024-03-31").splitlines(keepends=True)[1:]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("dfp_cia_aberta_DRE_con_2024.csv", (december + "".join(march)).encode("latin1"))
    response = type("Response", (), {"content": buffer.getvalue(), "raise_for_status": lambda self: None})
    monkeypatch.setattr(filings.requests, "get", lambda *a, **k: response())
    df = filings.fetch_cvm_dfp_normalized(2024, [1], out_path=tmp_path / "x.parquet")
    assert df["value"].tolist() == [1000.0]


def test_every_index_asset_has_a_config() -> None:
    index = {p.name for p in (CONFIGS / "ibovespa").glob("*.json")}
    assert index <= {p.name for p in CONFIGS.glob("*.json")}
    for name in index:
        config = json.loads((CONFIGS / name).read_text(encoding="utf-8"))
        assert config["ticker"].lower() == Path(name).stem
        assert len(config["entity_id"]) == 6
        assert min(config["market"][k] for k in ("shares", "current_price", "market_cap")) > 0
