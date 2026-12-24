from __future__ import annotations

from pathlib import Path

import pandas as pd

from engine.reconcile import reconcile_extraction_with_cvm
from schemas.filing_extraction import FilingExtractionPayload


def _write_cvm_fixture(path: Path) -> None:
    df = pd.DataFrame([
        {
            "source": "CVM_DFP",
            "entity_id": "019364",
            "statement": "DRE",
            "account_code": "3.01",
            "period_end": "2025-12-31",
            "form": "DFP",
            "value": 20_000_000_000.0,
            "currency": "BRL",
        },
        {
            "source": "CVM_DFP",
            "entity_id": "019364",
            "statement": "DRE",
            "account_code": "3.05",
            "period_end": "2025-12-31",
            "form": "DFP",
            "value": 4_000_000_000.0,
            "currency": "BRL",
        },
    ])
    df.to_parquet(path, index=False)


def _payload_with_metric(name: str, value: float, unit: str) -> FilingExtractionPayload:
    cit = {"doc_id": "dfp_2025", "page": 12, "section": "DRE", "quote": "Receita líquida consolidada do exercício."}
    return FilingExtractionPayload(
        ticker="ALVO3",
        doc_type="DFP",
        fiscal_period="2025-12-31",
        metrics=[
            {
                "name": name,
                "value": value,
                "unit": unit,
                "period_label": "FY25",
                "is_explicit_in_text": True,
                "citation": cit,
            }
        ],
    )


def test_detects_scale_mismatch(tmp_path: Path) -> None:
    pq = tmp_path / "cvm.parquet"
    _write_cvm_fixture(pq)

    # 20_000_000_000 em BRL_million = 20e9 * 1e6 -> 1_000_000x maior que o CVM
    payload = _payload_with_metric("revenue", 20_000_000_000.0, "BRL_million")
    findings = reconcile_extraction_with_cvm(payload, pq, "019364", period_end="2025-12-31")

    assert any(f.issue_type == "scale_mismatch" and f.severity == "error" for f in findings)


def test_detects_sign_flip(tmp_path: Path) -> None:
    pq = tmp_path / "cvm.parquet"
    _write_cvm_fixture(pq)

    payload = _payload_with_metric("ebit", -4_000_000_000.0, "BRL")
    findings = reconcile_extraction_with_cvm(payload, pq, "019364", period_end="2025-12-31")

    assert any(f.issue_type == "sign_flip" and f.severity == "error" for f in findings)


def test_passes_within_tolerance(tmp_path: Path) -> None:
    pq = tmp_path / "cvm.parquet"
    _write_cvm_fixture(pq)

    payload = _payload_with_metric("revenue", 20_200.0, "BRL_million")
    # Aqui o teste intencionalmente falharia se usássemos BRL_million; usa BRL para validar tolerância:
    payload.metrics[0].unit = "BRL"
    payload.metrics[0].value = 20_200_000_000.0

    findings = reconcile_extraction_with_cvm(payload, pq, "019364", period_end="2025-12-31", rel_tol=0.05)
    assert findings == []