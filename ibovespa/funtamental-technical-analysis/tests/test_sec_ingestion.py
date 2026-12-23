from __future__ import annotations

from pathlib import Path

import pytest

from ingestion import filings
from run_valuation import run_pipeline


def _flow(annual: float, ytd: float, prior_ytd: float, quarter: float) -> list[dict]:
    return [
        {"start": "2024-01-01", "end": "2024-12-31", "val": annual, "form": "10-K", "filed": "2025-02-10"},
        {"start": "2024-01-01", "end": "2024-06-30", "val": prior_ytd, "form": "10-Q", "filed": "2025-08-01"},
        {"start": "2025-01-01", "end": "2025-06-30", "val": ytd, "form": "10-Q", "filed": "2025-08-01"},
        # Trimestre isolado com o mesmo fim do acumulado
        {"start": "2025-04-01", "end": "2025-06-30", "val": quarter, "form": "10-Q", "filed": "2025-08-01"},
    ]


def _stock(value: float, end: str = "2025-06-30") -> list[dict]:
    return [{"end": end, "val": value, "form": "10-Q", "filed": "2025-08-01"}]


FACTS = {
    "Revenues": [{"start": "2018-01-01", "end": "2018-12-31", "val": 1.0, "form": "10-K", "filed": "2019-02-01"}],
    "RevenueFromContractWithCustomerExcludingAssessedTax": _flow(1000.0, 600.0, 480.0, 310.0),
    "OperatingIncomeLoss": _flow(200.0, 130.0, 90.0, 70.0),
    "DepreciationDepletionAndAmortization": _flow(40.0, 24.0, 20.0, 12.0),
    "CashAndCashEquivalentsAtCarryingValue": _stock(100.0),
    "ShortTermBorrowings": _stock(999.0, end="2015-12-31"),
    "CommercialPaper": _stock(20.0),
    "LongTermDebtCurrent": _stock(30.0),
    "LongTermDebtNoncurrent": _stock(150.0),
    "MinorityInterest": _stock(25.0),
}


class _Response:
    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return {
            "entityName": "ACME",
            "facts": {"us-gaap": {t: {"label": t, "units": {"USD": rows}} for t, rows in FACTS.items()}},
        }


def test_sec_pipeline_ttm_debt_and_minorities(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(filings.requests, "get", lambda *a, **k: _Response())
    snapshot = run_pipeline({
        "ticker": "ACME",
        "source": "SEC",
        "entity_id": "123",
        "processed_dir": str(tmp_path),
        "output_dir": str(tmp_path / "out"),
        "market": {"market_cap": 1000.0, "shares": 100.0},
        "assumptions": {
            "growth_rates": [0.05], "ebit_margin_target": 0.2, "tax_rate": 0.2, "wacc": 0.1, "terminal_growth": 0.03,
        },
    })

    audit = snapshot["audit"]
    assert snapshot["entity_id"] == "0000000123"
    assert audit["da_ttm"] == 44.0
    assert audit["ebitda_proxy"] == 284.0
    assert audit["debt_total"] == 200.0
    assert audit["debt_account"] == "CommercialPaper+LongTermDebtCurrent+LongTermDebtNoncurrent"
    assert audit["minority_interest"] == 25.0
    dcf = snapshot["dcf"]
    assert dcf["equity_value"] == pytest.approx(dcf["ev"] + 100.0 - 200.0 - 25.0)
    # EV de mercado = 1000 + 100 + 25 sobre receita TTM = 1000 + 600 - 480
    first_row = (tmp_path / "out" / "multiples.csv").read_text().splitlines()[1].split(",")
    assert float(first_row[4]) == pytest.approx(1125.0 / 1120.0)
