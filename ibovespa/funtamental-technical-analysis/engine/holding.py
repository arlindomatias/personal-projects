"""Soma das partes: participações listadas a preço de mercado, demais itens da holding pelo valor contábil."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import pandas as pd

from engine.guardrails import ValuationAlert


def closing_prices(tickers: list[str], date: str, files: list[Path]) -> dict[str, float]:
    frames = [pd.read_parquet(f, filters=[("ticker", "in", tickers)], columns=["date", "ticker", "close"]) for f in files]
    prices = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", "ticker", "close"])
    found = prices[prices["date"] == pd.Timestamp(date)].set_index("ticker")["close"].to_dict()
    missing = sorted(set(tickers) - set(found))
    if missing:
        raise ValueError(f"Sem preço da B3 em {date} para {missing}. Rode: python -m ingestion.prices")
    return {t: float(found[t]) for t in tickers}


def run_sum_of_parts(holding: dict, prices: dict[str, float], shares: float) -> dict:
    parts = [
        {"name": s["ticker"], "basis": "mercado", "shares": s["shares"], "price": prices[s["ticker"]],
         "value": s["shares"] * prices[s["ticker"]]}
        for s in holding["listed"]
    ] + [{"name": i["name"], "basis": "contábil", "value": i["value"]} for i in holding["book_items"]]
    listed_value = sum(p["value"] for p in parts if p["basis"] == "mercado")
    book_value = sum(p["value"] for p in parts if p["basis"] == "contábil")
    equity = listed_value + book_value
    for p in parts:
        p["value_per_share"] = p["value"] / shares
    return {
        "model": "holding",
        "balance_date": holding["balance_date"],
        "parts": parts,
        "listed_value": listed_value,
        "book_value_net": book_value,
        "equity_value": equity,
        "fair_value_per_share": equity / shares,
    }


def sensitivity_listed_price(out: dict, shares: float, shifts: list[float]) -> pd.DataFrame:
    """Valor por ação quando os preços das controladas listadas variam juntos."""
    values = [(out["listed_value"] * (1.0 + s) + out["book_value_net"]) / shares for s in shifts]
    df = pd.DataFrame({"fair_value_per_share": values}, index=[f"{s:+.0%}" for s in shifts])
    df.index.name = "listed_price_shift"
    return df


def evaluate_holding_guardrails(fair_value_per_share: float) -> dict:
    alerts = [ValuationAlert(
        code="HOLDING_AT_MARKET_PRICES",
        severity="warning",
        message=(
            "Valor justo usa preços de mercado das controladas listadas. Mede o desconto da holding, "
            "não se as controladas estão caras ou baratas."
        ),
        suggested_check="Avaliar as controladas pelos próprios fundamentos antes de recomendar.",
    )]
    if fair_value_per_share <= 0:
        alerts.append(ValuationAlert(
            code="INVALID_FAIR_VALUE",
            severity="error",
            message="Valor justo por ação menor ou igual a zero.",
            observed=fair_value_per_share,
            threshold=0.0,
            suggested_check="Conferir participações, dívida da holding e número de ações.",
        ))
    errors = sum(a.severity == "error" for a in alerts)
    return {
        "can_publish_memo": errors == 0,
        "requires_explicit_caveats": True,
        "error_count": errors,
        "warning_count": len(alerts) - errors,
        "alerts": [asdict(a) for a in alerts],
    }
