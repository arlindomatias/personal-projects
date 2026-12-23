from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import math

import numpy as np
import pandas as pd

from engine.adapter import _pick_latest_value, load_normalized_entity
from engine.guardrails import GuardrailConfig, ValuationAlert

BANK_DEFAULT_ALIASES: dict[str, list[str]] = {
    "book_equity": ["2.07.01", "2.07"],
    "net_income": ["3.11.01", "3.11", "3.09"],
    "dividends_paid": ["6.03.04"],
    "minority_interest": [],  # Preencher quando book_equity for o patrimônio consolidado total
}


@dataclass
class BankValuationInput:
    book_equity_0: float
    net_income_0: float
    shares: float
    ke: float
    sustainable_roe: float
    terminal_growth: float
    growth_rates: list[float]
    dividends_paid_0: float | None = None
    payout_ratio: float | None = None


def calc_cost_of_equity(rf: float, beta: float, erp: float) -> float:
    return float(rf) + float(beta) * float(erp)


def build_bank_input_from_parquet(
    parquet_path: Path,
    entity_id: str,
    shares: float,
    assumptions: dict,
    aliases: dict[str, list[str]] | None = None,
) -> tuple[BankValuationInput, dict]:
    """Lê o Parquet normalizado da CVM e monta BankValuationInput + auditoria."""
    alias_map = {**BANK_DEFAULT_ALIASES, **(aliases or {})}
    df = load_normalized_entity(parquet_path, entity_id)
    source = str(df["source"].iloc[0])

    book_equity, eq_code, eq_date = _pick_latest_value(df, alias_map["book_equity"], prefer_annual=False)
    net_income, ni_code, ni_date = _pick_latest_value(df, alias_map["net_income"], prefer_annual=True)
    div_raw, div_code, div_date = _pick_latest_value(df, alias_map["dividends_paid"], prefer_annual=True)

    missing = [k for k, v in [("book_equity", book_equity), ("net_income", net_income)] if v is None]
    if missing:
        raise KeyError(f"Contas bancárias obrigatórias ausentes para {entity_id}: {missing}")

    minority, _, _ = _pick_latest_value(df, alias_map["minority_interest"], prefer_annual=False)
    book_equity -= minority or 0.0

    div_paid = abs(float(div_raw)) if div_raw is not None else None
    observed_roe = float(net_income) / float(book_equity) if float(book_equity) > 0 else 0.0

    ke = assumptions.get("ke")
    if ke is None:
        ke = calc_cost_of_equity(
            rf=assumptions["risk_free_rate"],
            beta=assumptions["beta"],
            erp=assumptions["equity_risk_premium"],
        )

    sustainable_roe = float(assumptions.get("sustainable_roe", observed_roe))
    payout_ratio = (
        float(assumptions["payout_ratio"])
        if assumptions.get("payout_ratio") is not None
        else None
    )

    inp = BankValuationInput(
        book_equity_0=float(book_equity),
        net_income_0=float(net_income),
        shares=float(shares),
        ke=float(ke),
        sustainable_roe=sustainable_roe,
        terminal_growth=float(assumptions.get("terminal_growth", 0.04)),
        growth_rates=[float(g) for g in assumptions.get("growth_rates", [0.05, 0.05, 0.04, 0.04, 0.04])],
        dividends_paid_0=div_paid,
        payout_ratio=payout_ratio,
    )

    audit = {
        "source": source,
        "entity_id": str(entity_id),
        "currency": str(df["currency"].iloc[0]) if "currency" in df.columns else "BRL",
        "book_equity_account": eq_code,
        "book_equity_period_end": eq_date,
        "net_income_account": ni_code,
        "net_income_period_end": ni_date,
        "dividends_account": div_code,
        "dividends_period_end": div_date,
        "observed_roe": observed_roe,
        "ke_used": float(ke),
    }
    return inp, audit


def run_bank_valuation(
    inp: BankValuationInput,
    primary_method: str = "justified_pb",
) -> dict:
    """
    Executa valuation bancário via:
      1. P/VP Justo (Gordon Growth sobre ROE): (ROE - g) / (Ke - g) * PL
      2. DDM (2 estágios): dividendos projetados + perpetuidade descontados a Ke
    """
    if inp.shares <= 0:
        raise ValueError("shares deve ser positivo.")
    if inp.book_equity_0 <= 0:
        raise ValueError("book_equity_0 deve ser positivo para P/VP justo.")
    if inp.ke <= inp.terminal_growth:
        raise ValueError(
            f"Custo de capital próprio (Ke={inp.ke:.4f}) deve ser maior que g ({inp.terminal_growth:.4f})."
        )

    observed_roe = inp.net_income_0 / inp.book_equity_0
    bvps = inp.book_equity_0 / inp.shares
    eps = inp.net_income_0 / inp.shares

    # 1. P/VP Justo (Gordon sobre ROE)
    justified_pb = (inp.sustainable_roe - inp.terminal_growth) / (inp.ke - inp.terminal_growth)
    pb_equity_value = justified_pb * inp.book_equity_0
    pb_fair_value_per_share = pb_equity_value / inp.shares

    # 2. DDM (Dividend Discount Model em 2 estágios)
    if inp.payout_ratio is not None:
        base_div = max(0.0, inp.net_income_0 * inp.payout_ratio)
        payout_used = inp.payout_ratio
        div_source = "net_income_x_payout_ratio"
    elif inp.dividends_paid_0 is not None:
        base_div = max(0.0, inp.dividends_paid_0)
        payout_used = (base_div / inp.net_income_0) if inp.net_income_0 > 0 else 0.0
        div_source = "cvm_dividends_paid"
    else:
        base_div = 0.0
        payout_used = 0.0
        div_source = "unavailable"

    ddm_available = base_div > 0 and len(inp.growth_rates) > 0
    if ddm_available:
        prev_div = base_div
        disc_divs: list[float] = []
        n = len(inp.growth_rates)
        for i, g in enumerate(inp.growth_rates, start=1):
            div_i = prev_div * (1.0 + g)
            disc_divs.append(div_i / ((1.0 + inp.ke) ** i))
            prev_div = div_i

        terminal_div = prev_div * (1.0 + inp.terminal_growth)
        tv = terminal_div / (inp.ke - inp.terminal_growth)
        pv_tv = tv / ((1.0 + inp.ke) ** n)
        ddm_equity_value = sum(disc_divs) + pv_tv
        ddm_fair_value_per_share = ddm_equity_value / inp.shares
        ddm_tv_share = pv_tv / ddm_equity_value if ddm_equity_value else 0.0
    else:
        pv_tv = 0.0
        ddm_equity_value = 0.0
        ddm_fair_value_per_share = 0.0
        ddm_tv_share = 0.0

    if primary_method == "ddm" and ddm_available:
        fair_value = ddm_fair_value_per_share
        equity_value = ddm_equity_value
    elif primary_method == "blend" and ddm_available:
        fair_value = 0.5 * (pb_fair_value_per_share + ddm_fair_value_per_share)
        equity_value = 0.5 * (pb_equity_value + ddm_equity_value)
    else:
        fair_value = pb_fair_value_per_share
        equity_value = pb_equity_value
        primary_method = "justified_pb"

    return {
        "model": "bank",
        "primary_method": primary_method,
        "book_equity_0": inp.book_equity_0,
        "net_income_0": inp.net_income_0,
        "bvps": bvps,
        "eps": eps,
        "observed_roe": observed_roe,
        "sustainable_roe": inp.sustainable_roe,
        "ke": inp.ke,
        "terminal_growth": inp.terminal_growth,
        "justified_pb": justified_pb,
        "pb_equity_value": pb_equity_value,
        "pb_fair_value_per_share": pb_fair_value_per_share,
        "ddm_available": ddm_available,
        "dividend_base_0": base_div,
        "dividend_source": div_source,
        "payout_ratio_used": payout_used,
        "ddm_pv_tv": pv_tv,
        "ddm_tv_share_of_equity": ddm_tv_share,
        "ddm_equity_value": ddm_equity_value,
        "ddm_fair_value_per_share": ddm_fair_value_per_share,
        "equity_value": equity_value,
        "fair_value_per_share": fair_value,
    }


def sensitivity_ke_vs_roe(
    base_input: BankValuationInput,
    ke_grid: list[float],
    roe_grid: list[float],
) -> pd.DataFrame:
    """Matriz de sensibilidade de preço justo por ação (P/VP justo): Ke x ROE sustentável."""
    matrix = np.full((len(ke_grid), len(roe_grid)), np.nan, dtype=float)
    bvps = base_input.book_equity_0 / base_input.shares

    for i, ke in enumerate(ke_grid):
        for j, roe in enumerate(roe_grid):
            if ke <= base_input.terminal_growth:
                continue
            justified_pb = (roe - base_input.terminal_growth) / (ke - base_input.terminal_growth)
            matrix[i, j] = justified_pb * bvps

    df = pd.DataFrame(
        matrix,
        index=[f"Ke {k*100:.1f}%" for k in ke_grid],
        columns=[f"ROE {r*100:.1f}%" for r in roe_grid],
    )
    df.index.name = "ke_vs_roe"
    return df


def _is_finite(val: float | None) -> bool:
    return val is not None and isinstance(val, (int, float)) and math.isfinite(val)


def evaluate_bank_guardrails(
    *,
    ke: float,
    terminal_growth: float,
    observed_roe: float,
    sustainable_roe: float,
    fair_value_per_share: float,
    ddm_tv_share: float | None = None,
    currency: str = "BRL",
    config: GuardrailConfig | None = None,
) -> dict:
    """Valida premissas específicas de valuation bancário (P/VP justo + DDM)."""
    cfg = config or GuardrailConfig()
    alerts: list[ValuationAlert] = []

    spread = ke - terminal_growth
    if terminal_growth >= ke:
        alerts.append(
            ValuationAlert(
                code="KE_LE_G",
                severity="error",
                message="Crescimento terminal (g) é maior ou igual ao custo de capital próprio (Ke).",
                observed=terminal_growth,
                threshold=ke,
                suggested_check="Reduzir g ou revisar premissas de Ke (Rf, beta, ERP).",
            )
        )
    elif spread < cfg.min_wacc_minus_g:
        alerts.append(
            ValuationAlert(
                code="KE_G_SPREAD_TIGHT",
                severity="warning",
                message="Spread (Ke - g) muito estreito; P/VP justo e TV do DDM ficam muito sensíveis.",
                observed=spread,
                threshold=cfg.min_wacc_minus_g,
                suggested_check="Inspecionar matriz Ke x ROE e justificar perpetuidade.",
            )
        )

    g_cap = cfg.max_terminal_growth_usd if currency.upper() == "USD" else cfg.max_terminal_growth_brl
    if terminal_growth > g_cap:
        alerts.append(
            ValuationAlert(
                code="TERMINAL_G_HIGH",
                severity="warning",
                message=f"Crescimento terminal (g) acima do teto prudencial para {currency.upper()}.",
                observed=terminal_growth,
                threshold=g_cap,
                suggested_check="Confirmar se g é nominal e compatível com crescimento de longo prazo do setor.",
            )
        )

    if sustainable_roe <= 0:
        alerts.append(
            ValuationAlert(
                code="ROE_NON_POSITIVE",
                severity="error",
                message="ROE sustentável não positivo; modelo P/VP justo perde validade.",
                observed=sustainable_roe,
                threshold=0.0,
                suggested_check="Revisar ciclo de provisões e rentabilidade normalizada.",
            )
        )
    elif observed_roe > 0 and sustainable_roe > observed_roe * 1.5:
        alerts.append(
            ValuationAlert(
                code="SUSTAINABLE_ROE_ABOVE_OBSERVED",
                severity="warning",
                message=(
                    f"ROE sustentável ({sustainable_roe*100:.1f}%) está mais de 50% acima "
                    f"do ROE observado ({observed_roe*100:.1f}%)."
                ),
                observed=sustainable_roe,
                threshold=observed_roe,
                suggested_check="Justificar normalização de provisões, NIM ou eficiência no memo.",
            )
        )

    if _is_finite(ddm_tv_share) and ddm_tv_share >= cfg.tv_share_warn:
        alerts.append(
            ValuationAlert(
                code="DDM_TV_SHARE_HIGH",
                severity="warning",
                message="Peso elevado do Valor Terminal no DDM.",
                observed=ddm_tv_share,
                threshold=cfg.tv_share_warn,
                suggested_check="Avaliar sensibilidade do DDM a Ke e g.",
            )
        )

    if not _is_finite(fair_value_per_share) or fair_value_per_share <= cfg.min_implied_price:
        alerts.append(
            ValuationAlert(
                code="INVALID_FAIR_VALUE",
                severity="error",
                message="Valor justo por ação não finito ou menor/igual a zero.",
                observed=fair_value_per_share,
                threshold=cfg.min_implied_price,
                suggested_check="Verificar Patrimônio Líquido, ROE sustentável, Ke e número de ações.",
            )
        )

    errors = [a for a in alerts if a.severity == "error"]
    warnings = [a for a in alerts if a.severity == "warning"]

    return {
        "can_publish_memo": len(errors) == 0,
        "requires_explicit_caveats": len(alerts) > 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "alerts": [asdict(a) for a in alerts],
    }
