from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

CVM_DFP_ZIP_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{year}.zip"


def detect_model_from_accounts(dre_df: pd.DataFrame, bpp_df: pd.DataFrame | None = None) -> str:
    """Detecta 'bank' ou 'dcf' com base na nomenclatura das contas CVM da companhia."""
    dre_301 = dre_df[dre_df["CD_CONTA"].astype(str) == "3.01"]["DS_CONTA"].astype(str).str.lower()
    if dre_301.str.contains("intermediação financeira|intermediacao financeira", regex=True).any():
        return "bank"

    if bpp_df is not None and not bpp_df.empty:
        bpp_20201 = bpp_df[bpp_df["CD_CONTA"].astype(str) == "2.02.01"]["DS_CONTA"].astype(str).str.lower()
        if bpp_20201.str.contains("depósito|deposito", regex=True).any():
            return "bank"

    return "dcf"


def _read_cvm_csv(zf: zipfile.ZipFile, key: str) -> pd.DataFrame:
    member = next((m for m in zf.namelist() if key in m and m.endswith(".csv")), None)
    if member is None:
        return pd.DataFrame()
    df = pd.read_csv(io.BytesIO(zf.read(member)), sep=";", encoding="latin1", dtype={"CD_CVM": str})
    if "ORDEM_EXERC" in df.columns:
        df = df[df["ORDEM_EXERC"].astype(str).str.upper() == "ÚLTIMO"]
    return df


def _extract_net_income_brl(dre_df: pd.DataFrame) -> float | None:
    for code in ("3.11.01", "3.11", "3.09"):
        sub = dre_df[dre_df["CD_CONTA"].astype(str) == code].copy()
        if sub.empty:
            continue
        if "VERSAO" in sub.columns:
            sub = sub.sort_values("VERSAO")
        row = sub.iloc[-1]
        scale = 1_000.0 if str(row.get("ESCALA_MOEDA", "MIL")).strip().upper() == "MIL" else 1.0
        val = pd.to_numeric(row["VL_CONTA"], errors="coerce")
        if pd.notna(val):
            return float(val) * scale
    return None


def build_config_template(
    *,
    ticker: str,
    cvm_code: str,
    year: int,
    model: str,
    period_end: str | None = None,
    current_price: float | None = None,
    shares: float | None = None,
    market_cap: float | None = None,
    net_income_ttm: float | None = None,
) -> dict:
    ticker_up = ticker.strip().upper()
    cvm6 = str(int(cvm_code)).zfill(6)
    p_end = period_end or f"{year}-12-31"

    mcap = market_cap
    if mcap is None and current_price is not None and shares is not None:
        mcap = float(current_price) * float(shares)

    market: dict[str, float | None] = {
        "current_price": float(current_price) if current_price is not None else None,
        "market_cap": float(mcap) if mcap is not None else 0.0,
        "shares": float(shares) if shares is not None else 0.0,
    }
    if net_income_ttm is not None:
        market["net_income_ttm"] = float(net_income_ttm)

    if model == "bank":
        return {
            "ticker": ticker_up,
            "source": "CVM",
            "model": "bank",
            "primary_method": "justified_pb",
            "entity_id": cvm6,
            "year": int(year),
            "period_end": p_end,
            "reconcile_rel_tol": 0.05,
            "output_dir": f"outputs/{ticker_up}",
            "market": market,
            "assumptions": {
                "risk_free_rate": 0.125,
                "equity_risk_premium": 0.055,
                "beta": 1.0,
                "sustainable_roe": 0.14,
                "terminal_growth": 0.05,
                "growth_rates": [0.06, 0.06, 0.05, 0.05, 0.04],
            },
            "sensitivity": {
                "ke_grid": [0.15, 0.16, 0.17, 0.18, 0.19],
                "roe_grid": [0.08, 0.10, 0.12, 0.14, 0.16],
            },
        }

    return {
        "ticker": ticker_up,
        "source": "CVM",
        "model": "dcf",
        "entity_id": cvm6,
        "year": int(year),
        "period_end": p_end,
        "reconcile_rel_tol": 0.05,
        "output_dir": f"outputs/{ticker_up}",
        "market": market,
        "assumptions": {
            "growth_rates": [0.08, 0.07, 0.06, 0.05, 0.05],
            "ebit_margin_target": 0.18,
            "tax_rate": 0.34,
            "sales_to_capital": 2.0,
            "risk_free_rate": 0.125,
            "equity_risk_premium": 0.055,
            "beta": 1.0,
            "cost_of_debt_pre_tax": 0.135,
            "debt_weight": 0.20,
            "terminal_growth": 0.045,
        },
        "peers": [],
        "sensitivity": {
            "wacc_grid": [0.125, 0.135, 0.145, 0.155, 0.165],
            "g_grid": [0.030, 0.035, 0.040, 0.045, 0.050],
        },
    }


def _fetch_cvm_zip(year: int) -> zipfile.ZipFile:
    url = CVM_DFP_ZIP_URL.format(year=year)
    print(f"Baixando {url} ...", file=sys.stderr)
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(resp.content))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Busca CD_CVM na CVM e gera template configs/<ticker>.json para run_valuation.py."
    )
    parser.add_argument("--ticker", required=True, help="Ticker na B3 (ex.: VALE3, ITUB4).")
    parser.add_argument("--search", help="Termo para buscar em DENOM_CIA (padrão: letras do ticker).")
    parser.add_argument("--cvm-code", help="CD_CVM conhecido (pula a busca por nome).")
    parser.add_argument("--year", type=int, default=2025, help="Ano do DFP da CVM (padrão: 2025).")
    parser.add_argument(
        "--model",
        choices=["auto", "dcf", "bank"],
        default="auto",
        help="Modelo de valuation (padrão: auto).",
    )
    parser.add_argument("--current-price", type=float, help="Preço atual por ação (opcional).")
    parser.add_argument("--shares", type=float, help="Total de ações ON+PN (opcional).")
    parser.add_argument("--market-cap", type=float, help="Valor de mercado total (opcional).")
    parser.add_argument("--out", type=Path, help="Caminho do JSON de saída (padrão: configs/<ticker>.json).")
    parser.add_argument("--force", action="store_true", help="Sobrescreve arquivo existente.")
    parser.add_argument("--list-only", action="store_true", help="Apenas lista empresas correspondentes.")
    args = parser.parse_args()

    ticker = args.ticker.strip().upper()
    out_path = args.out or Path("configs") / f"{ticker.lower()}.json"

    with _fetch_cvm_zip(args.year) as zf:
        dre_all = _read_cvm_csv(zf, "DRE_con")
        if dre_all.empty:
            raise SystemExit(f"DRE_con não encontrada no DFP {args.year}.")

        if args.cvm_code:
            cvm_int = int(args.cvm_code)
            matches = dre_all[pd.to_numeric(dre_all["CD_CVM"], errors="coerce") == cvm_int][
                ["CD_CVM", "DENOM_CIA"]
            ].drop_duplicates()
        else:
            term = args.search or "".join(ch for ch in ticker if ch.isalpha())
            matches = dre_all[
                dre_all["DENOM_CIA"].astype(str).str.contains(term, case=False, na=False)
            ][["CD_CVM", "DENOM_CIA"]].drop_duplicates().sort_values("DENOM_CIA")

        if matches.empty:
            raise SystemExit("Nenhuma empresa encontrada na CVM com esse critério.")

        if args.list_only or len(matches) > 1:
            print(matches.to_string(index=False))
            if len(matches) > 1 and not args.list_only:
                print("\nMais de uma empresa encontrada. Rode novamente com --cvm-code <CD_CVM>.", file=sys.stderr)
                raise SystemExit(2)
            return

        cvm_code = str(matches.iloc[0]["CD_CVM"])
        company_name = str(matches.iloc[0]["DENOM_CIA"])

        dre_co = dre_all[dre_all["CD_CVM"].astype(str) == cvm_code]
        bpp_all = _read_cvm_csv(zf, "BPP_con")
        bpp_co = bpp_all[bpp_all["CD_CVM"].astype(str) == cvm_code] if not bpp_all.empty else pd.DataFrame()

        model = args.model
        if model == "auto":
            model = detect_model_from_accounts(dre_co, bpp_co)

        period_end = None
        if "DT_REFER" in dre_co.columns and not dre_co.empty:
            dt = pd.to_datetime(dre_co["DT_REFER"], errors="coerce").dropna()
            if not dt.empty:
                period_end = dt.max().strftime("%Y-%m-%d")

        ni_brl = _extract_net_income_brl(dre_co)

    if out_path.exists() and not args.force:
        raise SystemExit(f"Arquivo já existe: {out_path}. Use --force para sobrescrever.")

    config = build_config_template(
        ticker=ticker,
        cvm_code=cvm_code,
        year=args.year,
        model=model,
        period_end=period_end,
        current_price=args.current_price,
        shares=args.shares,
        market_cap=args.market_cap,
        net_income_ttm=ni_brl,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Empresa: {company_name} (CD_CVM={config['entity_id']})")
    print(f"Modelo detectado/escolhido: {model}")
    print(f"Arquivo gerado: {out_path}")
    if config["market"]["shares"] <= 0:
        print("Pendências antes de rodar: preencha market.shares, market.market_cap (e/ou current_price) e revise assumptions.")
    else:
        print(f"Pronto para rodar: python run_valuation.py --config {out_path}")


if __name__ == "__main__":
    main()
