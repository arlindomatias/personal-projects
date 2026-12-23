from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from engine.adapter import (
    MarketSnapshot,
    PeerEntry,
    build_dcf_input_from_parquet,
    build_multiples_table,
)
from engine.backtest import BacktestConfig, run_walk_forward_backtest
from engine.dcf import run_dcf
from engine.guardrails import evaluate_valuation_guardrails
from engine.sensitivity import compute_implied_ev_ebitda, sensitivity_wacc_vs_g
from llm.memo import build_memo_prompt
from llm.verify_citations import verify_citations
from schemas.filing_extraction import FilingExtractionPayload
from tests.test_reconcile_cvm import reconcile_extraction_with_cvm

# Importa as funções de ingestão do módulo anterior (ou ajuste o path conforme seu pacote)
from ingestion.filings import fetch_cvm_dfp_normalized, fetch_sec_companyfacts_normalized


CURRENCY_SYMBOLS = {
    "BRL": "R$",
    "REAL": "R$",
    "USD": "US$",
}


def _format_money(value: float, currency: str, decimals: int = 2) -> str:
    code = currency.strip().upper()
    symbol = CURRENCY_SYMBOLS.get(code, code)
    num = float(value)
    sign = "-" if num < 0 else ""
    return f"{sign}{symbol} {abs(num):,.{decimals}f}"


def _build_price_comparison(
    fair_value: float,
    market: MarketSnapshot,
    currency: str,
) -> dict[str, Any]:
    if market.current_price is not None:
        current_price = float(market.current_price) * float(market.fx_to_statement_ccy)
        source = "market.current_price"
    elif market.shares > 0:
        current_price = (float(market.market_cap) * float(market.fx_to_statement_ccy)) / float(market.shares)
        source = "derived_market_cap_over_shares"
    else:
        current_price = None
        source = "unavailable"

    if current_price is None or current_price <= 0:
        return {
            "current_price": None,
            "current_price_source": source,
            "current_price_formatted": None,
            "fair_value_per_share": fair_value,
            "fair_value_per_share_formatted": _format_money(fair_value, currency),
            "diff_per_share": None,
            "diff_per_share_formatted": None,
            "upside_downside_pct": None,
            "upside_downside_pct_formatted": None,
            "margin_of_safety_pct": None,
            "margin_of_safety_pct_formatted": None,
            "valuation_status": "indisponivel",
        }

    diff = float(fair_value) - current_price
    upside_pct = ((float(fair_value) / current_price) - 1.0) * 100.0
    margin_of_safety_pct = (
        (1.0 - (current_price / float(fair_value))) * 100.0
        if fair_value > 0
        else None
    )

    if upside_pct > 5.0:
        status = "subavaliada"
    elif upside_pct < -5.0:
        status = "sobreavaliada"
    else:
        status = "em linha"

    return {
        "current_price": current_price,
        "current_price_source": source,
        "current_price_formatted": _format_money(current_price, currency),
        "fair_value_per_share": float(fair_value),
        "fair_value_per_share_formatted": _format_money(fair_value, currency),
        "diff_per_share": diff,
        "diff_per_share_formatted": _format_money(diff, currency),
        "upside_downside_pct": upside_pct,
        "upside_downside_pct_formatted": f"{upside_pct:+.2f}%",
        "margin_of_safety_pct": margin_of_safety_pct,
        "margin_of_safety_pct_formatted": (
            f"{margin_of_safety_pct:.2f}%" if margin_of_safety_pct is not None else None
        ),
        "valuation_status": status,
    }


def _sha256_payload(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _load_json(path: Path | None) -> dict:
    if path is None:
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def run_pipeline(config: dict) -> dict:
    source = config["source"].upper()
    ticker = config["ticker"]
    entity_id = str(config["entity_id"])
    out_dir = Path(config.get("output_dir", f"outputs/{ticker}"))
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ingestão (se o Parquet ainda não existir ou force_download=True)
    processed_dir = Path(config.get("processed_dir", "data/processed"))
    force_download = bool(config.get("force_download", False))

    if source == "CVM":
        year = int(config["year"])
        parquet_path = processed_dir / f"cvm_dfp_{year}_normalized.parquet"
        if force_download or not parquet_path.exists():
            fetch_cvm_dfp_normalized(
                year=year,
                cvm_codes=[int(entity_id)],
                out_dir=processed_dir,
            )
    elif source == "SEC":
        cik10 = entity_id.zfill(10)
        parquet_path = processed_dir / f"sec_cik_{cik10}_normalized.parquet"
        if force_download or not parquet_path.exists():
            user_agent = config.get("sec_user_agent", "ResearchBot research@example.com")
            fetch_sec_companyfacts_normalized(
                cik=cik10,
                user_agent=user_agent,
                out_dir=processed_dir,
            )
    else:
        raise ValueError(f"Fonte não suportada: {source}. Use 'CVM' ou 'SEC'.")

    # 2. Verificação de citações e reconciliação (opcional, quando há extração do LLM)
    reconciliation_report: dict[str, Any] = {
        "enabled": False,
        "has_blocking_errors": False,
        "citation_check": None,
        "findings": [],
    }
    extraction_cfg = config.get("extraction")
    if extraction_cfg:
        payload = FilingExtractionPayload.model_validate(extraction_cfg["payload"])
        chunk_lookup: dict[tuple[str, int], str] = {}
        for item in extraction_cfg.get("chunks", []):
            key = (str(item["doc_id"]), int(item["page"]))
            chunk_lookup[key] = f"{chunk_lookup.get(key, '')}\n{item['text']}".strip()

        cit_report = verify_citations(payload, chunk_lookup)
        findings = (
            reconcile_extraction_with_cvm(
                payload=payload,
                cvm_parquet_path=parquet_path,
                entity_id=entity_id,
                period_end=config.get("period_end"),
                rel_tol=float(config.get("reconcile_rel_tol", 0.05)),
            )
            if source == "CVM"
            else []
        )

        blocking_findings = [f for f in findings if f.severity == "error"]
        reconciliation_report = {
            "enabled": True,
            "has_blocking_errors": len(blocking_findings) > 0,
            "citation_check": cit_report,
            "findings": [asdict(f) for f in findings],
        }

    # 3. Mercado, pares e premissas -> DcfInput
    mkt_cfg = config["market"]
    market = MarketSnapshot(
        entity_id=entity_id,
        market_cap=float(mkt_cfg["market_cap"]),
        shares=float(mkt_cfg["shares"]),
        current_price=(
            float(mkt_cfg["current_price"]) if mkt_cfg.get("current_price") is not None else None
        ),
        ebitda_ttm=mkt_cfg.get("ebitda_ttm"),
        net_income_ttm=mkt_cfg.get("net_income_ttm"),
        fx_to_statement_ccy=float(mkt_cfg.get("fx_to_statement_ccy", 1.0)),
    )

    peers = [PeerEntry(**p) for p in config.get("peers", [])]
    assumptions = config["assumptions"]

    dcf_input, audit = build_dcf_input_from_parquet(
        parquet_path=parquet_path,
        entity_id=entity_id,
        market=market,
        assumptions=assumptions,
    )

    # 4. Motor DCF + Múltiplos
    dcf_out = run_dcf(dcf_input)
    multiples_df = build_multiples_table(
        target_ticker=ticker,
        dcf_input=dcf_input,
        audit=audit,
        market=market,
        peers=peers,
    )

    peer_median_row = multiples_df.loc[multiples_df["ticker"] == "PEER_MEDIAN"]
    peer_median_ev_ebitda = (
        float(peer_median_row["ev_ebitda"].iloc[0]) if not peer_median_row.empty else None
    )

    ebitda_base = market.ebitda_ttm or audit.get("ebitda_proxy")
    multiples_comp = (
        compute_implied_ev_ebitda(
            dcf_out=dcf_out,
            dcf_input=dcf_input,
            ebitda_base=float(ebitda_base),
            peer_median_ev_ebitda=peer_median_ev_ebitda,
        )
        if ebitda_base and float(ebitda_base) > 0
        else {
            "dcf_ev": float(dcf_out["ev"]),
            "ebitda_base": None,
            "implied_ev_ebitda": None,
            "peer_median_ev_ebitda": peer_median_ev_ebitda,
            "spread_vs_peers_pct": None,
            "implied_price_at_peer_median": None,
        }
    )

    # 5. Matrizes de sensibilidade
    sens_cfg = config.get("sensitivity", {})
    wacc_grid = sens_cfg.get("wacc_grid", [0.105, 0.115, 0.125, 0.135, 0.145])
    g_grid = sens_cfg.get("g_grid", [0.025, 0.030, 0.035, 0.040, 0.045])

    px_matrix = sensitivity_wacc_vs_g(dcf_input, wacc_grid, g_grid, metric="fair_value_per_share")
    tv_matrix = sensitivity_wacc_vs_g(dcf_input, wacc_grid, g_grid, metric="tv_share_of_ev")
    mult_matrix = (
        sensitivity_wacc_vs_g(
            dcf_input, wacc_grid, g_grid, ebitda_base=float(ebitda_base), metric="implied_ev_ebitda"
        )
        if ebitda_base and float(ebitda_base) > 0
        else pd.DataFrame()
    )

    # 6. Guardrails (combinando travas matemáticas + bloqueio de reconciliação)
    currency = audit.get("currency") or ("USD" if source == "SEC" else "BRL")
    guardrails = evaluate_valuation_guardrails(
        wacc=dcf_input.wacc,
        terminal_growth=dcf_input.terminal_growth,
        tv_share_of_ev=float(dcf_out["tv_share_of_ev"]),
        fair_value_per_share=float(dcf_out["fair_value_per_share"]),
        currency=currency,
        implied_ev_ebitda=multiples_comp.get("implied_ev_ebitda"),
        peer_median_ev_ebitda=peer_median_ev_ebitda,
    )
    if reconciliation_report["has_blocking_errors"]:
        guardrails["can_publish_memo"] = False
        guardrails["requires_explicit_caveats"] = True

    # 7. Comparação preço estimado vs. preço mais recente + prompt do memo
    currency_iso = currency.strip().upper().replace("REAL", "BRL")
    price_comparison = _build_price_comparison(
        fair_value=float(dcf_out["fair_value_per_share"]),
        market=market,
        currency=currency_iso,
    )
    memo_prompt = build_memo_prompt(
        ticker=ticker,
        dcf_out=dcf_out,
        multiples_comp=multiples_comp,
        guardrails=guardrails,
        price_comparison=price_comparison,
    )

    # 8. Persistência de artefatos e snapshot auditável
    dcf_formatted = {
        "ev": _format_money(dcf_out["ev"], currency_iso),
        "pv_tv": _format_money(dcf_out["pv_tv"], currency_iso),
        "equity_value": _format_money(dcf_out["equity_value"], currency_iso),
        "fair_value_per_share": _format_money(dcf_out["fair_value_per_share"], currency_iso),
        "tv_share_of_ev": f"{float(dcf_out['tv_share_of_ev']) * 100:.2f}%",
    }
    snapshot = {
        "snapshot_hash": _sha256_payload(config),
        "ticker": ticker,
        "source": source,
        "entity_id": entity_id,
        "currency": currency_iso,
        "parquet_path": str(parquet_path),
        "audit": audit,
        "dcf": dcf_out,
        "dcf_formatted": dcf_formatted,
        "price_comparison": price_comparison,
        "multiples_comparison": multiples_comp,
        "reconciliation": reconciliation_report,
        "guardrails": guardrails,
    }

    # 9. Backtest walk-forward opcional (quando config["backtest"] estiver presente)
    bt_cfg = config.get("backtest")
    if bt_cfg:
        ohlcv_df = pd.read_parquet(bt_cfg["ohlcv_path"])
        universe_rows = [
            {
                "ticker": ticker,
                "available_date": bt_cfg.get("available_date", config.get("period_end")),
                "eligible": bool(guardrails["can_publish_memo"]),
            }
        ]
        # Opcional: incluir pares ou outros snapshots já avaliados no mesmo diretório
        for extra in bt_cfg.get("universe_records", []):
            universe_rows.append(extra)

        universe_df = pd.DataFrame(universe_rows)
        bt_res = run_walk_forward_backtest(
            ohlcv=ohlcv_df,
            valuation_universe=universe_df,
            config=BacktestConfig(**bt_cfg.get("params", {})),
        )
        snapshot["backtest_metrics"] = bt_res["metrics"]
        bt_res["equity_curve"].to_csv(out_dir / "backtest_equity_curve.csv", header=["equity"])
        bt_res["weights"].to_csv(out_dir / "backtest_weights.csv")

    (out_dir / "valuation_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    multiples_df.to_csv(out_dir / "multiples.csv", index=False)
    px_matrix.to_csv(out_dir / "sensitivity_price.csv")
    tv_matrix.to_csv(out_dir / "sensitivity_tv_share.csv")
    if not mult_matrix.empty:
        mult_matrix.to_csv(out_dir / "sensitivity_implied_ev_ebitda.csv")
    (out_dir / "memo_prompt.txt").write_text(memo_prompt, encoding="utf-8")

    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline híbrido de valuation (CVM/SEC + DCF + LLM).")
    parser.add_argument("--config", type=Path, required=True, help="Caminho do JSON de configuração.")
    args = parser.parse_args()

    config = _load_json(args.config)
    snapshot = run_pipeline(config)
    pc = snapshot["price_comparison"]
    print(
        json.dumps(
            {
                "snapshot_hash": snapshot["snapshot_hash"],
                "ticker": snapshot["ticker"],
                "currency": snapshot["currency"],
                "fair_value_per_share": round(float(snapshot["dcf"]["fair_value_per_share"]), 2),
                "fair_value_per_share_formatted": snapshot["dcf_formatted"]["fair_value_per_share"],
                "current_price": (
                    round(float(pc["current_price"]), 2) if pc["current_price"] is not None else None
                ),
                "current_price_formatted": pc["current_price_formatted"],
                "current_price_source": pc["current_price_source"],
                "diff_per_share_formatted": pc["diff_per_share_formatted"],
                "upside_downside_pct": (
                    round(float(pc["upside_downside_pct"]), 2)
                    if pc["upside_downside_pct"] is not None
                    else None
                ),
                "upside_downside_pct_formatted": pc["upside_downside_pct_formatted"],
                "margin_of_safety_pct_formatted": pc["margin_of_safety_pct_formatted"],
                "valuation_status": pc["valuation_status"],
                "can_publish_memo": snapshot["guardrails"]["can_publish_memo"],
                "error_count": snapshot["guardrails"]["error_count"],
                "warning_count": snapshot["guardrails"]["warning_count"],
                "reconciliation_blocking_errors": snapshot["reconciliation"]["has_blocking_errors"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()