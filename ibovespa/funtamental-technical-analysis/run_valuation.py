from __future__ import annotations

import argparse
import hashlib
import json
import math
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
from engine.bank_valuation import (
    build_bank_input_from_parquet,
    evaluate_bank_guardrails,
    run_bank_valuation,
    sensitivity_ke_vs_roe,
)
from engine.dcf import run_dcf
from engine.guardrails import ValuationAlert, evaluate_valuation_guardrails
from engine.holding import (
    closing_prices,
    evaluate_holding_guardrails,
    run_sum_of_parts,
    sensitivity_listed_price,
)
from engine.technical import compute_technical_snapshot
from engine.sensitivity import compute_implied_ev_ebitda, sensitivity_wacc_vs_g
from llm.memo import build_memo_prompt
from llm.verify_citations import verify_citations
from schemas.filing_extraction import FilingExtractionPayload
from engine.reconcile import reconcile_extraction_with_cvm

# Importa as funções de ingestão do módulo anterior (ou ajuste o path conforme seu pacote)
from ingestion.filings import fetch_cvm_dfp_normalized, fetch_sec_companyfacts_normalized
from ingestion.prices import load_adjusted_prices, price_files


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


def _sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _code_files() -> list[Path]:
    root = Path(__file__).resolve().parent
    packages = ("engine", "ingestion", "llm", "schemas")
    return [root / "run_valuation.py"] + [f for p in packages for f in sorted((root / p).glob("*.py"))]


def _nan_to_none(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _nan_to_none(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_nan_to_none(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


def _apply_reconciliation_blocks(guardrails: dict, report: dict) -> None:
    """Registra bloqueios de citação e reconciliação como alertas visíveis no memo."""
    if not report["has_blocking_errors"]:
        return
    alerts = [
        ValuationAlert(
            code="CITATION_REJECTED",
            severity="error",
            message=f"Citação rejeitada em {r['owner']}: {r['reason']}.",
            suggested_check="Conferir doc_id, página e trecho literal no documento original.",
        )
        for r in report["citation_check"]["rejected_quotes"]
    ] + [
        ValuationAlert(
            code=f"RECONCILIATION_{f['issue_type'].upper()}",
            severity="error",
            message=f["message"],
            observed=f["llm_value_brl"],
            threshold=f["cvm_value_brl"],
            suggested_check="Conferir valor, sinal e unidade extraídos contra a CVM.",
        )
        for f in report["findings"]
        if f["severity"] == "error"
    ]
    guardrails["alerts"].extend(asdict(a) for a in alerts)
    guardrails["error_count"] += len(alerts)
    guardrails["can_publish_memo"] = False
    guardrails["requires_explicit_caveats"] = True


def _flag_unreviewed_assumptions(guardrails: dict, config: dict) -> None:
    if config.get("assumptions_reviewed", True):
        return
    guardrails["alerts"].append(asdict(ValuationAlert(
        code="ASSUMPTIONS_NOT_REVIEWED",
        severity="warning",
        message="Premissas genéricas de template; o valor justo ainda não representa uma análise do ativo.",
        suggested_check="Revisar assumptions e definir assumptions_reviewed como true.",
    )))
    guardrails["warning_count"] += 1
    guardrails["requires_explicit_caveats"] = True


def _build_technical(ticker: str, files: list[Path]) -> dict:
    if not files:
        return {"available": False, "reason": "Sem preços locais. Rode: python -m ingestion.prices"}
    prices, events = load_adjusted_prices(ticker, files)
    if prices.empty:
        return {"available": False, "reason": f"{ticker} não encontrado nos preços da B3."}
    return _nan_to_none(compute_technical_snapshot(prices, events))


def _load_json(path: Path | None) -> dict:
    if path is None:
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def run_pipeline(config: dict) -> dict:
    bt_cfg = config.get("backtest")
    if bt_cfg and not bt_cfg.get("available_date"):
        raise ValueError(
            "backtest.available_date é obrigatório: use a data de entrega do DFP/10-K, não period_end."
        )

    for record in (bt_cfg or {}).get("universe_records", []):
        missing = [k for k in ("ticker", "available_date", "eligible", "fair_value_per_share") if record.get(k) is None]
        if missing:
            raise ValueError(f"backtest.universe_records sem campos obrigatórios: {missing} em {record}")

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
        scope = config.get("statement_scope", "con")
        suffix = "" if scope == "con" else f"_{scope}"
        parquet_path = processed_dir / f"cvm_dfp_{year}_{entity_id}{suffix}_normalized.parquet"
        if force_download or not parquet_path.exists():
            fetch_cvm_dfp_normalized(
                year=year,
                cvm_codes=[int(entity_id)],
                out_dir=processed_dir,
                out_path=parquet_path,
                scope=scope,
            )
    elif source == "SEC":
        entity_id = cik10 = entity_id.zfill(10)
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

    b3_files = price_files(processed_dir) if source == "CVM" else []
    technical = _build_technical(ticker, b3_files)
    input_hashes = {
        "data_sha256": _sha256_files([parquet_path] + b3_files + ([Path(bt_cfg["ohlcv_path"])] if bt_cfg else [])),
        "code_sha256": _sha256_files(_code_files()),
    }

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
            "has_blocking_errors": len(blocking_findings) > 0 or cit_report["rejected_count"] > 0,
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
        price_date=mkt_cfg.get("price_date"),
        net_income_ttm=mkt_cfg.get("net_income_ttm"),
        fx_to_statement_ccy=float(mkt_cfg.get("fx_to_statement_ccy", 1.0)),
    )

    model = str(config.get("model", "dcf")).lower()
    assumptions = config["assumptions"] if model != "holding" else {}

    if model == "bank":
        bank_input, audit = build_bank_input_from_parquet(
            parquet_path=parquet_path,
            entity_id=entity_id,
            shares=market.shares,
            assumptions=assumptions,
            aliases=config.get("aliases"),
        )
        bank_out = run_bank_valuation(
            bank_input,
            primary_method=str(config.get("primary_method", "justified_pb")),
        )

        sens_cfg = config.get("sensitivity", {})
        ke_grid = sens_cfg.get("ke_grid", [0.14, 0.15, 0.16, 0.17, 0.18])
        roe_grid = sens_cfg.get("roe_grid", [0.08, 0.10, 0.12, 0.14, 0.16])
        px_matrix = sensitivity_ke_vs_roe(bank_input, ke_grid, roe_grid)
        tv_matrix = pd.DataFrame()
        mult_matrix = pd.DataFrame()

        currency_iso = (audit.get("currency") or "BRL").strip().upper().replace("REAL", "BRL")
        guardrails = evaluate_bank_guardrails(
            ke=bank_input.ke,
            terminal_growth=bank_input.terminal_growth,
            observed_roe=float(bank_out["observed_roe"]),
            sustainable_roe=bank_input.sustainable_roe,
            fair_value_per_share=float(bank_out["fair_value_per_share"]),
            ddm_tv_share=float(bank_out["ddm_tv_share_of_equity"]) if bank_out["ddm_available"] else None,
            currency=currency_iso,
        )
        _apply_reconciliation_blocks(guardrails, reconciliation_report)
        _flag_unreviewed_assumptions(guardrails, config)

        price_comparison = _build_price_comparison(
            fair_value=float(bank_out["fair_value_per_share"]),
            market=market,
            currency=currency_iso,
        )
        cur_px = price_comparison["current_price"]
        current_pb = (cur_px / bank_out["bvps"]) if (cur_px and bank_out["bvps"] > 0) else None
        current_pe = (cur_px / bank_out["eps"]) if (cur_px and bank_out["eps"] > 0) else None
        div_yield_pct = (
            ((bank_out["dividend_base_0"] / market.shares) / cur_px) * 100.0
            if (cur_px and cur_px > 0 and bank_out["dividend_base_0"] > 0)
            else None
        )
        multiples_comp = {
            "current_pb": current_pb,
            "justified_pb": float(bank_out["justified_pb"]),
            "current_pe": current_pe,
            "observed_roe_pct": float(bank_out["observed_roe"]) * 100.0,
            "sustainable_roe_pct": float(bank_out["sustainable_roe"]) * 100.0,
            "dividend_yield_pct": div_yield_pct,
            "payout_ratio_used_pct": float(bank_out["payout_ratio_used"]) * 100.0,
        }
        multiples_df = pd.DataFrame([{"ticker": ticker, **multiples_comp}])

        bank_formatted = {
            "book_equity_0": _format_money(bank_out["book_equity_0"], currency_iso),
            "net_income_0": _format_money(bank_out["net_income_0"], currency_iso),
            "bvps": _format_money(bank_out["bvps"], currency_iso),
            "eps": _format_money(bank_out["eps"], currency_iso),
            "dividend_per_share_0": _format_money(bank_out["dividend_base_0"] / market.shares, currency_iso),
            "pb_fair_value_per_share": _format_money(bank_out["pb_fair_value_per_share"], currency_iso),
            "ddm_fair_value_per_share": (
                _format_money(bank_out["ddm_fair_value_per_share"], currency_iso)
                if bank_out["ddm_available"]
                else None
            ),
            "fair_value_per_share": _format_money(bank_out["fair_value_per_share"], currency_iso),
            "equity_value": _format_money(bank_out["equity_value"], currency_iso),
        }

        memo_prompt = build_memo_prompt(
            ticker=ticker,
            dcf_out=bank_out,
            multiples_comp=multiples_comp,
            guardrails=guardrails,
            price_comparison=price_comparison,
            technical=technical,
        )
        snapshot = {
            "snapshot_hash": _sha256_payload({"config": config, **input_hashes}),
            **input_hashes,
            "ticker": ticker,
            "source": source,
            "model": "bank",
            "primary_method": bank_out["primary_method"],
            "entity_id": entity_id,
            "currency": currency_iso,
            "parquet_path": str(parquet_path),
            "audit": audit,
            "bank_valuation": bank_out,
            "valuation_formatted": bank_formatted,
            "price_comparison": price_comparison,
            "technical": technical,
            "multiples_comparison": multiples_comp,
            "reconciliation": reconciliation_report,
            "guardrails": guardrails,
        }
    elif model == "dcf":
        peers = [PeerEntry(**p) for p in config.get("peers", [])]

        dcf_input, audit = build_dcf_input_from_parquet(
            parquet_path=parquet_path,
            entity_id=entity_id,
            market=market,
            assumptions=assumptions,
            aliases=config.get("aliases"),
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

        multiples_comp = _nan_to_none(multiples_comp)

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
        _apply_reconciliation_blocks(guardrails, reconciliation_report)
        _flag_unreviewed_assumptions(guardrails, config)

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
            technical=technical,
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
            "snapshot_hash": _sha256_payload({"config": config, **input_hashes}),
            **input_hashes,
            "ticker": ticker,
            "source": source,
            "model": "dcf",
            "entity_id": entity_id,
            "currency": currency_iso,
            "parquet_path": str(parquet_path),
            "audit": audit,
            "dcf_input": asdict(dcf_input),
            "dcf": dcf_out,
            "dcf_formatted": dcf_formatted,
            "price_comparison": price_comparison,
            "technical": technical,
            "multiples_comparison": multiples_comp,
            "reconciliation": reconciliation_report,
            "guardrails": guardrails,
        }
    elif model == "holding":
        holding = config["holding"]
        prices = closing_prices([s["ticker"] for s in holding["listed"]], mkt_cfg["price_date"], b3_files)
        holding_out = run_sum_of_parts(holding, prices, market.shares)
        fair_value = float(holding_out["fair_value_per_share"])

        px_matrix = sensitivity_listed_price(holding_out, market.shares, [-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3])
        tv_matrix = pd.DataFrame()
        mult_matrix = pd.DataFrame()

        guardrails = evaluate_holding_guardrails(fair_value)
        _apply_reconciliation_blocks(guardrails, reconciliation_report)
        _flag_unreviewed_assumptions(guardrails, config)

        price_comparison = _build_price_comparison(fair_value=fair_value, market=market, currency="BRL")
        multiples_comp = {"price_to_nav": price_comparison["current_price"] / fair_value if fair_value > 0 else None}
        multiples_df = pd.DataFrame([{"ticker": ticker, **multiples_comp}])

        memo_prompt = build_memo_prompt(
            ticker=ticker,
            dcf_out=holding_out,
            multiples_comp=multiples_comp,
            guardrails=guardrails,
            price_comparison=price_comparison,
            technical=technical,
        )
        snapshot = {
            "snapshot_hash": _sha256_payload({"config": config, **input_hashes}),
            **input_hashes,
            "ticker": ticker,
            "source": source,
            "model": "holding",
            "entity_id": entity_id,
            "currency": "BRL",
            "parquet_path": str(parquet_path),
            "holding_valuation": holding_out,
            "price_comparison": price_comparison,
            "technical": technical,
            "multiples_comparison": multiples_comp,
            "reconciliation": reconciliation_report,
            "guardrails": guardrails,
        }
    else:
        raise ValueError(f"Modelo não suportado: {model}. Use 'dcf', 'bank' ou 'holding'.")

    # 9. Backtest walk-forward opcional (quando config["backtest"] estiver presente)
    if bt_cfg:
        ohlcv_df = pd.read_parquet(bt_cfg["ohlcv_path"])
        universe_rows = [
            {
                "ticker": ticker,
                "available_date": bt_cfg["available_date"],
                "eligible": bool(guardrails["can_publish_memo"]),
                "fair_value_per_share": price_comparison["fair_value_per_share"] / market.fx_to_statement_ccy,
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

    snapshot = _nan_to_none(snapshot)
    (out_dir / "valuation_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False, default=str, allow_nan=False),
        encoding="utf-8",
    )
    multiples_df.to_csv(out_dir / "multiples.csv", index=False)
    px_matrix.to_csv(out_dir / "sensitivity_price.csv")
    if not tv_matrix.empty:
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
    model = snapshot.get("model", "dcf")
    summary: dict[str, Any] = {
        "snapshot_hash": snapshot["snapshot_hash"],
        "ticker": snapshot["ticker"],
        "model": model,
        "currency": snapshot["currency"],
        "fair_value_per_share": round(float(pc["fair_value_per_share"]), 2),
        "fair_value_per_share_formatted": pc["fair_value_per_share_formatted"],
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
    }
    if model == "bank":
        bv = snapshot["bank_valuation"]
        bf = snapshot["valuation_formatted"]
        mc = snapshot["multiples_comparison"]
        summary.update({
            "primary_method": bv["primary_method"],
            "pb_fair_value_formatted": bf["pb_fair_value_per_share"],
            "ddm_fair_value_formatted": bf["ddm_fair_value_per_share"],
            "bvps_formatted": bf["bvps"],
            "observed_roe_pct": round(float(mc["observed_roe_pct"]), 2),
            "sustainable_roe_pct": round(float(mc["sustainable_roe_pct"]), 2),
            "current_pb": round(float(mc["current_pb"]), 2) if mc["current_pb"] is not None else None,
            "justified_pb": round(float(mc["justified_pb"]), 2),
            "dividend_yield_pct": (
                round(float(mc["dividend_yield_pct"]), 2)
                if mc["dividend_yield_pct"] is not None
                else None
            ),
        })
    technical = snapshot["technical"]
    summary["technical"] = (
        {
            k: round(v, 2) if isinstance(v, float) else v
            for k, v in technical.items()
            if k in ("as_of", "close", "trend", "rsi_14", "rsi_zone", "momentum_63d_pct",
                     "volatility_21d_ann_pct", "drawdown_252d_pct")
        }
        if technical["available"]
        else technical["reason"]
    )
    summary.update({
        "can_publish_memo": snapshot["guardrails"]["can_publish_memo"],
        "error_count": snapshot["guardrails"]["error_count"],
        "warning_count": snapshot["guardrails"]["warning_count"],
        "reconciliation_blocking_errors": snapshot["reconciliation"]["has_blocking_errors"],
    })
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()