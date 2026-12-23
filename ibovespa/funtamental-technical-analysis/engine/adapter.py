from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import numpy as np
import pandas as pd

# Reutiliza DcfInput / calc_wacc definidos no motor de DCF
from engine.dcf import DcfInput, calc_wacc


@dataclass
class MarketSnapshot:
    entity_id: str
    market_cap: float          # Valor de mercado total (ex.: ON + PN ou shares * preço)
    shares: float              # Número de ações de referência para valor por ação
    current_price: float | None = None  # Preço mais recente por ação (opcional)
    ebitda_ttm: float | None = None
    net_income_ttm: float | None = None
    fx_to_statement_ccy: float = 1.0  # Se market_cap/current_price vierem em outra moeda


@dataclass
class PeerEntry:
    ticker: str
    ev: float
    market_cap: float
    ebitda: float | None = None
    ebit: float | None = None
    net_income: float | None = None
    revenue: float | None = None


DEFAULT_ALIASES: dict[str, list[str]] = {
    # Códigos CVM (DFP consolidado) + tags US-GAAP (SEC XBRL)
    "revenue": [
        "3.01",
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
    ],
    "ebit": [
        "3.05",
        "OperatingIncomeLoss",
    ],
    "net_income": [
        "3.11",
        "3.09",
        "NetIncomeLoss",
    ],
    "cash": [
        "1.01.01",
        "CashAndCashEquivalentsAtCarryingValue",
    ],
    "short_term_debt": [
        "2.01.04",
        "ShortTermBorrowings",
        "DebtCurrent",
    ],
    "long_term_debt": [
        "2.02.01",
        "LongTermDebtNoncurrent",
    ],
    "da": [
        "6.01.01.02",
        "DepreciationDepletionAndAmortization",
    ],
}


def _pick_latest_value(
    df: pd.DataFrame,
    aliases: list[str],
    prefer_annual: bool = True,
) -> tuple[float | None, str | None, str | None]:
    """Busca o valor mais recente para uma lista ordenada de aliases de conta."""
    sub = df[df["account_code"].isin(aliases)].copy()
    if sub.empty:
        return None, None, None

    sub["period_end_dt"] = pd.to_datetime(sub["period_end"], errors="coerce")
    sub = sub.dropna(subset=["period_end_dt", "value"])
    if sub.empty:
        return None, None, None

    if "form" in sub.columns and prefer_annual:
        annual = sub[sub["form"].isin(["DFP", "10-K", "20-F"])]
        if not annual.empty:
            sub = annual

    # Ordena por prioridade do alias, depois por data mais recente
    alias_rank = {code: idx for idx, code in enumerate(aliases)}
    sub["alias_rank"] = sub["account_code"].map(alias_rank).fillna(999)
    sub = sub.sort_values(["period_end_dt", "alias_rank"], ascending=[False, True])

    row = sub.iloc[0]
    return float(row["value"]), str(row["account_code"]), row["period_end_dt"].strftime("%Y-%m-%d")


def _compute_sec_ttm_flow(df: pd.DataFrame, aliases: list[str]) -> float | None:
    """
    Para SEC XBRL, tenta calcular TTM somando os últimos 4 trimestres (10-Q)
    não sobrepostos; se não houver 4 trimestres válidos, cai no último anual.
    """
    sub = df[
        (df["form"] == "10-Q")
        & (df["account_code"].isin(aliases))
        & (df["period_start"].notna())
    ].copy()

    if not sub.empty:
        sub["start_dt"] = pd.to_datetime(sub["period_start"], errors="coerce")
        sub["end_dt"] = pd.to_datetime(sub["period_end"], errors="coerce")
        sub["days"] = (sub["end_dt"] - sub["start_dt"]).dt.days
        # Filtra períodos trimestrais típicos (~75 a 105 dias)
        q = sub[(sub["days"] >= 75) & (sub["days"] <= 105)].sort_values("end_dt", ascending=False)
        q = q.drop_duplicates(subset=["end_dt"], keep="first").head(4)
        if len(q) == 4:
            return float(q["value"].sum())

    val, _, _ = _pick_latest_value(df, aliases, prefer_annual=True)
    return val


def load_normalized_entity(parquet_path: Path, entity_id: str) -> pd.DataFrame:
    df = pd.read_parquet(parquet_path)
    df["entity_id"] = df["entity_id"].astype(str)
    sub = df[df["entity_id"] == str(entity_id)].copy()
    if sub.empty:
        raise ValueError(f"Nenhuma linha encontrada para entity_id={entity_id} em {parquet_path}")
    return sub


def build_dcf_input_from_parquet(
    parquet_path: Path,
    entity_id: str,
    market: MarketSnapshot,
    assumptions: dict,
    aliases: dict[str, list[str]] | None = None,
) -> tuple[DcfInput, dict]:
    """
    Lê o Parquet normalizado (CVM ou SEC) e monta DcfInput + metadados de auditoria.
    """
    alias_map = {**DEFAULT_ALIASES, **(aliases or {})}
    df = load_normalized_entity(parquet_path, entity_id)
    source = str(df["source"].iloc[0])

    if source == "SEC_XBRL":
        revenue_0 = _compute_sec_ttm_flow(df, alias_map["revenue"])
        ebit_0 = _compute_sec_ttm_flow(df, alias_map["ebit"])
        da_0 = _compute_sec_ttm_flow(df, alias_map["da"])
    else:
        revenue_0, _, _ = _pick_latest_value(df, alias_map["revenue"], prefer_annual=True)
        ebit_0, _, _ = _pick_latest_value(df, alias_map["ebit"], prefer_annual=True)
        da_0, _, _ = _pick_latest_value(df, alias_map["da"], prefer_annual=True)

    # Contas de balanço (estoque): sempre a foto mais recente
    cash, cash_code, cash_date = _pick_latest_value(df, alias_map["cash"], prefer_annual=False)
    st_debt, _, _ = _pick_latest_value(df, alias_map["short_term_debt"], prefer_annual=False)
    lt_debt, debt_code, debt_date = _pick_latest_value(df, alias_map["long_term_debt"], prefer_annual=False)

    missing = [k for k, v in [("revenue_0", revenue_0), ("ebit_0", ebit_0), ("cash", cash)] if v is None]
    if missing:
        raise KeyError(f"Contas obrigatórias ausentes para {entity_id}: {missing}")

    cash_val = float(cash or 0.0)
    debt_val = float((st_debt or 0.0) + (lt_debt or 0.0))

    wacc = assumptions.get("wacc")
    if wacc is None:
        wacc = calc_wacc(
            rf=assumptions["risk_free_rate"],
            beta=assumptions["beta"],
            erp=assumptions["equity_risk_premium"],
            kd_pre_tax=assumptions["cost_of_debt_pre_tax"],
            tax=assumptions["tax_rate"],
            wd=assumptions["debt_weight"],
        )

    dcf_input = DcfInput(
        revenue_0=float(revenue_0),
        ebit_0=float(ebit_0),
        cash=cash_val,
        debt=debt_val,
        shares=float(market.shares),
        growth_rates=list(assumptions["growth_rates"]),
        ebit_margin_target=float(assumptions["ebit_margin_target"]),
        tax_rate=float(assumptions["tax_rate"]),
        sales_to_capital=float(assumptions.get("sales_to_capital", 2.0)),
        wacc=float(wacc),
        terminal_growth=float(assumptions.get("terminal_growth", 0.03)),
    )

    audit = {
        "source": source,
        "entity_id": str(entity_id),
        "currency": str(df["currency"].iloc[0]) if "currency" in df.columns else "",
        "cash_account": cash_code,
        "cash_period_end": cash_date,
        "debt_account": debt_code,
        "debt_period_end": debt_date,
        "debt_total": debt_val,
        "da_ttm": da_0,
        "ebitda_proxy": (float(ebit_0) + float(da_0)) if da_0 is not None else None,
        "wacc_used": float(wacc),
    }
    return dcf_input, audit


def build_multiples_table(
    target_ticker: str,
    dcf_input: DcfInput,
    audit: dict,
    market: MarketSnapshot,
    peers: Iterable[PeerEntry],
) -> pd.DataFrame:
    """
    Gera tabela de múltiplos para o alvo e comparáveis, incluindo
    medianas do grupo e valor intrínseco implícito por múltiplo.
    """
    mcap_target = market.market_cap * market.fx_to_statement_ccy
    net_debt_target = dcf_input.debt - dcf_input.cash
    ev_target = mcap_target + net_debt_target

    ebitda_target = market.ebitda_ttm if market.ebitda_ttm is not None else audit.get("ebitda_proxy")
    ni_target = market.net_income_ttm

    rows: list[dict] = [
        {
            "ticker": target_ticker,
            "is_target": True,
            "ev": ev_target,
            "market_cap": mcap_target,
            "ev_revenue": ev_target / dcf_input.revenue_0 if dcf_input.revenue_0 else np.nan,
            "ev_ebit": ev_target / dcf_input.ebit_0 if dcf_input.ebit_0 else np.nan,
            "ev_ebitda": (ev_target / ebitda_target) if ebitda_target else np.nan,
            "p_e": (mcap_target / ni_target) if ni_target else np.nan,
        }
    ]

    for p in peers:
        rows.append({
            "ticker": p.ticker,
            "is_target": False,
            "ev": p.ev,
            "market_cap": p.market_cap,
            "ev_revenue": (p.ev / p.revenue) if p.revenue else np.nan,
            "ev_ebit": (p.ev / p.ebit) if p.ebit else np.nan,
            "ev_ebitda": (p.ev / p.ebitda) if p.ebitda else np.nan,
            "p_e": (p.market_cap / p.net_income) if p.net_income else np.nan,
        })

    table = pd.DataFrame(rows)
    peer_df = table[~table["is_target"]]

    med_ev_rev = peer_df["ev_revenue"].median()
    med_ev_ebit = peer_df["ev_ebit"].median()
    med_ev_ebitda = peer_df["ev_ebitda"].median()
    med_pe = peer_df["p_e"].median()

    # Preço implícito por ação via mediana de pares (quando houver base)
    implied_px_ev_ebitda = (
        ((med_ev_ebitda * ebitda_target - net_debt_target) / dcf_input.shares)
        if (pd.notna(med_ev_ebitda) and ebitda_target and dcf_input.shares)
        else np.nan
    )
    implied_px_pe = (
        ((med_pe * ni_target) / dcf_input.shares)
        if (pd.notna(med_pe) and ni_target and dcf_input.shares)
        else np.nan
    )

    summary = pd.DataFrame([
        {
            "ticker": "PEER_MEDIAN",
            "is_target": False,
            "ev": np.nan,
            "market_cap": np.nan,
            "ev_revenue": med_ev_rev,
            "ev_ebit": med_ev_ebit,
            "ev_ebitda": med_ev_ebitda,
            "p_e": med_pe,
            "implied_px_ev_ebitda": implied_px_ev_ebitda,
            "implied_px_pe": implied_px_pe,
        }
    ])

    return pd.concat([table, summary], ignore_index=True)