from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal
import pandas as pd

from schemas.filing_extraction import ExtractedMetric, FilingExtractionPayload

IssueType = Literal[
    "missing_in_cvm",
    "unit_unknown",
    "sign_flip",
    "scale_mismatch",
    "value_mismatch",
    "period_mismatch",
]


@dataclass
class ReconciliationFinding:
    metric_name: str
    cvm_account_code: str
    issue_type: IssueType
    severity: Literal["warning", "error"]
    llm_value_brl: float | None
    cvm_value_brl: float | None
    ratio_llm_to_cvm: float | None
    rel_diff_pct: float | None
    message: str


UNIT_MULTIPLIERS = {
    "BRL": 1.0,
    "BRL_thousand": 1_000.0,
    "BRL_million": 1_000_000.0,
}

# Mapeamento padrão de métricas extraídas -> códigos de conta CVM (DFP/ITR consolidado)
DEFAULT_METRIC_TO_CVM: dict[str, list[str]] = {
    "revenue": ["3.01"],
    "revenue_ttm": ["3.01"],
    "ebit": ["3.05"],
    "ebit_ttm": ["3.05"],
    "net_income": ["3.11", "3.09"],
    "cash": ["1.01.01"],
    "cash_and_equiv": ["1.01.01"],
    "short_term_debt": ["2.01.04"],
    "long_term_debt": ["2.02.01"],
    "capex": ["6.02.02"],
}


def _to_brl(metric: ExtractedMetric) -> float | None:
    if metric.value is None:
        return None
    mult = UNIT_MULTIPLIERS.get(metric.unit)
    if mult is None:
        return None
    return float(metric.value) * mult


def _lookup_cvm_value(
    df_entity: pd.DataFrame,
    account_codes: list[str],
    period_end: str | None = None,
) -> tuple[float | None, str | None, str | None]:
    sub = df_entity[df_entity["account_code"].isin(account_codes)].copy()
    if sub.empty:
        return None, None, None

    sub["period_end_dt"] = pd.to_datetime(sub["period_end"], errors="coerce")
    sub = sub.dropna(subset=["period_end_dt", "value"])
    if sub.empty:
        return None, None, None

    if period_end:
        target_dt = pd.to_datetime(period_end, errors="coerce")
        exact = sub[sub["period_end_dt"] == target_dt]
        if not exact.empty:
            sub = exact

    rank_map = {code: i for i, code in enumerate(account_codes)}
    sub["rank"] = sub["account_code"].map(rank_map).fillna(999)
    sub = sub.sort_values(["period_end_dt", "rank"], ascending=[False, True])
    row = sub.iloc[0]
    return float(row["value"]), str(row["account_code"]), row["period_end_dt"].strftime("%Y-%m-%d")


def reconcile_extraction_with_cvm(
    payload: FilingExtractionPayload,
    cvm_parquet_path: Path,
    entity_id: str,
    period_end: str | None = None,
    rel_tol: float = 0.05,
    metric_to_cvm: dict[str, list[str]] | None = None,
) -> list[ReconciliationFinding]:
    """
    Cruza métricas numéricas extraídas pelo LLM com o Parquet normalizado da CVM
    e retorna achados de escala, sinal, período e divergência numérica.
    """
    mapping = {**DEFAULT_METRIC_TO_CVM, **(metric_to_cvm or {})}
    df = pd.read_parquet(cvm_parquet_path)
    df["entity_id"] = df["entity_id"].astype(str)
    df_entity = df[df["entity_id"] == str(entity_id)]

    findings: list[ReconciliationFinding] = []

    for metric in payload.metrics:
        if metric.value is None:
            continue

        codes = mapping.get(metric.name)
        if not codes:
            continue

        llm_brl = _to_brl(metric)
        if llm_brl is None:
            findings.append(
                ReconciliationFinding(
                    metric_name=metric.name,
                    cvm_account_code=",".join(codes),
                    issue_type="unit_unknown",
                    severity="error",
                    llm_value_brl=None,
                    cvm_value_brl=None,
                    ratio_llm_to_cvm=None,
                    rel_diff_pct=None,
                    message=f"Unidade desconhecida ('{metric.unit}') para {metric.name}; bloqueado antes do DCF.",
                )
            )
            continue

        cvm_val, matched_code, cvm_period = _lookup_cvm_value(df_entity, codes, period_end=period_end)
        if cvm_val is None or matched_code is None:
            findings.append(
                ReconciliationFinding(
                    metric_name=metric.name,
                    cvm_account_code=",".join(codes),
                    issue_type="missing_in_cvm",
                    severity="warning",
                    llm_value_brl=llm_brl,
                    cvm_value_brl=None,
                    ratio_llm_to_cvm=None,
                    rel_diff_pct=None,
                    message=f"Conta CVM {codes} não encontrada para entity_id={entity_id}.",
                )
            )
            continue

        if period_end and cvm_period and cvm_period != period_end:
            findings.append(
                ReconciliationFinding(
                    metric_name=metric.name,
                    cvm_account_code=matched_code,
                    issue_type="period_mismatch",
                    severity="warning",
                    llm_value_brl=llm_brl,
                    cvm_value_brl=cvm_val,
                    ratio_llm_to_cvm=(llm_brl / cvm_val) if cvm_val != 0 else None,
                    rel_diff_pct=None,
                    message=f"Período CVM ({cvm_period}) difere do esperado ({period_end}).",
                )
            )

        # 1. Checagem de sinal (quando ambos são não nulos)
        if llm_brl != 0 and cvm_val != 0 and (llm_brl > 0) != (cvm_val > 0):
            ratio = llm_brl / cvm_val
            abs_ratio = abs(ratio)
            # Se além do sinal também houver salto de potência de 10, sinaliza escala junto
            is_scale = any(abs(abs_ratio - k) / k < 0.15 for k in (1e-3, 1e-6, 1e3, 1e6))
            findings.append(
                ReconciliationFinding(
                    metric_name=metric.name,
                    cvm_account_code=matched_code,
                    issue_type="scale_mismatch" if is_scale else "sign_flip",
                    severity="error",
                    llm_value_brl=llm_brl,
                    cvm_value_brl=cvm_val,
                    ratio_llm_to_cvm=ratio,
                    rel_diff_pct=(abs(llm_brl - cvm_val) / abs(cvm_val)) * 100.0,
                    message=(
                        f"Sinal invertido (e possível erro de escala) em {metric.name} vs CVM {matched_code}: "
                        f"LLM={llm_brl:,.0f} vs CVM={cvm_val:,.0f}."
                    ),
                )
            )
            continue

        # 2. Checagem de escala (potências de 10 próximas de 1e-6, 1e-3, 1e3, 1e6)
        if cvm_val != 0:
            ratio = llm_brl / cvm_val
            scale_factors = (1e-6, 1e-3, 1e3, 1e6)
            matched_scale = next(
                (sf for sf in scale_factors if abs(ratio - sf) / sf <= 0.15),
                None,
            )
            if matched_scale is not None:
                findings.append(
                    ReconciliationFinding(
                        metric_name=metric.name,
                        cvm_account_code=matched_code,
                        issue_type="scale_mismatch",
                        severity="error",
                        llm_value_brl=llm_brl,
                        cvm_value_brl=cvm_val,
                        ratio_llm_to_cvm=ratio,
                        rel_diff_pct=(abs(ratio - 1.0)) * 100.0,
                        message=(
                            f"Divergência de escala (~{matched_scale:g}x) em {metric.name} vs CVM {matched_code}: "
                            f"LLM={llm_brl:,.0f} vs CVM={cvm_val:,.0f}."
                        ),
                    )
                )
                continue

            # 3. Divergência numérica geral fora da tolerância
            rel_diff = abs(llm_brl - cvm_val) / abs(cvm_val)
            if rel_diff > rel_tol:
                findings.append(
                    ReconciliationFinding(
                        metric_name=metric.name,
                        cvm_account_code=matched_code,
                        issue_type="value_mismatch",
                        severity="warning",
                        llm_value_brl=llm_brl,
                        cvm_value_brl=cvm_val,
                        ratio_llm_to_cvm=ratio,
                        rel_diff_pct=rel_diff * 100.0,
                        message=(
                            f"Diferença de {rel_diff*100:.1f}% (> {rel_tol*100:.1f}%) em {metric.name} "
                            f"vs CVM {matched_code}."
                        ),
                    )
                )

    return findings


# --- Testes automatizados (pytest) ---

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