"""Calibra crescimento, margem, giro, beta, peso da dívida, spread de crédito e juros por prazo dos configs DCF."""
from __future__ import annotations

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

import pandas as pd

from engine.adapter import lease_debt_accounts
from engine.dcf import wacc_by_term
from ingestion.filings import fetch_cvm_dfp_normalized
from ingestion.prices import adjust_for_splits, price_files
from ingestion.yield_curve import fetch_market_rates

CONFIGS = Path("configs")
# Ágio lido nas notas explicativas, para quem não o separa nas contas da CVM
GOODWILL_NOTES = Path("references/goodwill.json")
CYCLE_YEARS = 8
RECENT_YEARS = 3
PROJECTION_YEARS = 10
# Commodities e construtoras: a mediana precisa cobrir um ciclo inteiro
CYCLICAL = {
    "BEEF3", "BRAV3", "CMIN3", "CSNA3", "GGBR4", "GOAU4", "KLBN11", "MBRF3", "PETR3", "PETR4",
    "PRIO3", "SUZB3", "USIM5", "VALE3", "CURY3", "CYRE3", "DIRR3", "MRVE3", "TEND3",
}

# Grupos amplos o bastante para a mediana de crescimento não depender de uma empresa só
SECTORS = {
    "utilidade_publica": "AURE3 AXIA3 CMIG4 CPFE3 CPLE3 CSMG3 EGIE3 ENEV3 ENGI11 EQTL3 ISAE4 SBSP3 TAEE11",
    "materiais_basicos": "CMIN3 CSNA3 GGBR4 GOAU4 KLBN11 SUZB3 USIM5 VALE3",
    "petroleo_combustiveis": "BRAV3 CSAN3 PETR3 PETR4 PRIO3 UGPA3 VBBR3",
    "varejo": "ASAI3 AZZA3 CEAB3 LREN3 MGLU3 RADL3 VIVA3",
    "consumo_basico": "ABEV3 BEEF3 MBRF3 NATU3",
    "construcao": "CURY3 CYRE3 DIRR3 MRVE3 TEND3",
    "shoppings": "ALOS3 IGTI11 MULT3",
    "saude": "FLRY3 HAPV3 HYPE3 RDOR3",
    "transporte": "MOTV3 RAIL3 RENT3 VAMO3",
    "industria": "EMBJ3 POMO4 WEGE3",
    "tecnologia_telecom": "TIMS3 TOTS3 VIVT3",
    "educacao_lazer": "COGN3 SMFT3 YDUQ3",
    "bolsa": "B3SA3",
}
SECTOR_OF = {ticker: sector for sector, tickers in SECTORS.items() for ticker in tickers.split()}
DEBT_ACCOUNTS = {"2.01.04": "short_term_debt", "2.02.01": "long_term_debt"}

MARKET_TICKER = "BOVA11"
BETA_WEEKS = 104
MIN_BETA_WEEKS = 52
# Trocas de ticker sem interrupção de preço: o histórico anterior está no código antigo
FORMER_TICKERS = {"AXIA3": "ELET3", "EMBJ3": "EMBR3", "MBRF3": "MRFG3", "MOTV3": "CCRO3", "NATU3": "NTCO3"}

# Rating sintético de Damodaran, empresas não financeiras: (cobertura mínima, spread)
# https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ratings.html (lido em 2026-12-23)
SPREADS = [
    (8.5, 0.0040), (6.5, 0.0055), (5.5, 0.0070), (4.25, 0.0078), (3.0, 0.0089), (2.5, 0.0111), (2.25, 0.0138),
    (2.0, 0.0184), (1.75, 0.0275), (1.5, 0.0321), (1.25, 0.0509), (0.8, 0.0885), (0.65, 0.1261), (0.2, 0.16),
]
DEFAULT_SPREAD = 0.19


def operating_ebit(accounts: dict[str, float]) -> float:
    """EBIT da CVM sem o resultado de equivalência patrimonial."""
    return float(accounts.get("3.05", 0.0)) - float(accounts.get("3.04.06", 0.0))


def yearly_ratios(accounts: dict[str, float]) -> tuple[float | None, float | None]:
    """Margem EBIT e receita / capital operacional de um exercício."""
    def get(code: str) -> float:
        return float(accounts.get(code, 0.0))

    revenue = get("3.01")
    if revenue <= 0:
        return None, None
    # Patrimônio + dívida - caixa - aplicações - participações societárias - ágio
    capital = (
        get("2.03") + get("2.01.04") + get("2.02.01")
        - get("1.01.01") - get("1.01.02") - (get("1.02.02") - get("1.02.02.02")) - get("goodwill")
    )
    return operating_ebit(accounts) / revenue, (revenue / capital if capital > 0 else None)


def calibrate(history: list[dict[str, float]]) -> dict[str, float]:
    ratios = [yearly_ratios(a) for a in history]
    if all(s is None for _, s in ratios):
        # Capital sem ágio não positivo em todos os anos: usa o capital com ágio, que é conservador
        ratios = [yearly_ratios({**a, "goodwill": 0.0}) for a in history]
    return {
        "ebit_margin_target": round(median(m for m, _ in ratios if m is not None), 4),
        "sales_to_capital": round(median(s for _, s in ratios if s is not None), 2),
    }


def apply_debt_aliases(accounts: dict[str, float], aliases: dict[str, list[str]]) -> dict[str, float]:
    """Leva a dívida publicada em contas próprias da empresa para as contas padrão."""
    moved = {
        standard: next((accounts[code] for code in aliases[key] if code in accounts), 0.0)
        for standard, key in DEBT_ACCOUNTS.items() if key in aliases
    }
    return {**accounts, **moved}


def cvm_goodwill(accounts: pd.DataFrame) -> float:
    """Ágio aberto nas contas da CVM. Subcontas de uma conta já somada não contam de novo."""
    rows = accounts[
        accounts["account_code"].str.startswith("1.02.04.")
        & accounts["account_name"].str.contains("ágio|goodwill", case=False)
    ]
    codes = list(rows["account_code"])
    top = [not any(code.startswith(f"{other}.") for other in codes) for code in codes]
    return float(rows["value"][top].sum())


def fill_goodwill(history: list[dict[str, float]], notes: dict[int, float], first_year: int) -> None:
    """Usa o ágio das notas quando a CVM não o separa em nenhum ano.

    Ano sem nota recebe a proporção ágio / intangível do ano informado mais próximo.
    """
    if not notes or any(a.get("goodwill") for a in history):
        return
    for i, accounts in enumerate(history):
        nearest = min(notes, key=lambda y: abs(y - first_year - i))
        intangible = history[nearest - first_year].get("1.02.04", 0.0)
        share = min(1.0, notes[nearest] / intangible) if intangible else 0.0
        accounts["goodwill"] = share * accounts.get("1.02.04", 0.0)


def yearly_growth(history: list[dict[str, float]]) -> list[float]:
    """Crescimento nominal da receita entre exercícios seguidos com receita positiva."""
    revenues = [float(a.get("3.01", 0.0)) for a in history]
    return [new / old - 1.0 for old, new in zip(revenues, revenues[1:]) if old > 0 and new > 0]


def growth_path(start: float, terminal: float, years: int) -> list[float]:
    """Convergência linear do crescimento do setor, no ano 1, até o crescimento terminal, no último ano."""
    return [round(start + (terminal - start) * i / (years - 1), 4) for i in range(years)]


def weekly_returns(prices: pd.DataFrame, ticker: str) -> pd.Series:
    df, _ = adjust_for_splits(prices[prices["ticker"].isin([ticker, FORMER_TICKERS.get(ticker, ticker)])])
    return df.set_index("date")["close"].resample("W-FRI").last().pct_change(fill_method=None).dropna()


def blume_beta(asset: pd.Series, market: pd.Series) -> float:
    """Beta alavancado observado, com ajuste de Blume (2/3 do beta + 1/3 de 1,0)."""
    joined = pd.concat([asset, market], axis=1, keys=["asset", "market"]).dropna().tail(BETA_WEEKS)
    if len(joined) < MIN_BETA_WEEKS:
        raise ValueError(f"Histórico insuficiente para o beta: {len(joined)} semanas.")
    raw = joined["asset"].cov(joined["market"]) / joined["market"].var()
    return round(2.0 / 3.0 * raw + 1.0 / 3.0, 2)


def net_debt_weight(accounts: dict[str, float], market_cap: float) -> float:
    """Dívida líquida / (dívida líquida + valor de mercado + minoritários), a mesma base da ponte do DCF."""
    def get(code: str) -> float:
        return float(accounts.get(code, 0.0))

    net_debt = max(0.0, get("2.01.04") + get("2.02.01") - get("1.01.01") - get("1.01.02"))
    return round(net_debt / (net_debt + market_cap + get("2.03.09")), 4)


def interest_coverage(accounts: dict[str, float]) -> float | None:
    """EBIT / despesa financeira. Sem a despesa aberta na CVM, usa o resultado financeiro líquido."""
    expense = abs(float(accounts.get("3.06.02", 0.0))) or max(0.0, -float(accounts.get("3.06", 0.0)))
    return operating_ebit(accounts) / expense if expense else None


def credit_spread(history: list[dict[str, float]], rate_ratio: float) -> float:
    """Spread pela cobertura mediana. rate_ratio (juro EUA / Brasil) leva a cobertura à escala da tabela."""
    coverages = [c for c in map(interest_coverage, history) if c is not None]
    if not coverages:
        return SPREADS[0][1]
    coverage = median(coverages) / rate_ratio
    return next((spread for floor, spread in SPREADS if coverage >= floor), DEFAULT_SPREAD)


def wacc_grid(assumptions: dict) -> list[float]:
    """Grade de sensibilidade centrada no WACC da perpetuidade, em passos de 1 p.p."""
    wacc, _ = wacc_by_term(assumptions)
    center = round(wacc * 200) / 200
    return [round(center + step / 100, 4) for step in (-2, -1, 0, 1, 2)]


def load_histories(dcf_configs: list[dict], last_year: int) -> dict[str, list[dict[str, float]]]:
    """Contas da CVM de cada ticker, um dicionário por ano, com arrendamentos e ágio já tratados."""
    years = range(last_year - CYCLE_YEARS + 1, last_year + 1)
    ids: dict[str, set[int]] = {}
    for c in dcf_configs:
        ids.setdefault(c.get("statement_scope", "con"), set()).add(int(c["entity_id"]))
    jobs = [(scope, year) for scope in ids for year in years]

    with tempfile.TemporaryDirectory() as tmp:
        def fetch(job: tuple[str, int]) -> pd.DataFrame:
            scope, year = job
            return fetch_cvm_dfp_normalized(
                year=year, cvm_codes=sorted(ids[scope]), out_path=Path(tmp) / f"{scope}_{year}.parquet", scope=scope
            )

        with ThreadPoolExecutor(4) as pool:
            frames = dict(zip(jobs, pool.map(fetch, jobs)))

    goodwill_notes = json.loads(GOODWILL_NOTES.read_text(encoding="utf-8"))
    histories = {}
    for config in dcf_configs:
        history = []
        for year in years:
            df = frames[config.get("statement_scope", "con"), year]
            df = df[df["entity_id"].astype(str) == config["entity_id"]].drop_duplicates("account_code")
            accounts = apply_debt_aliases(df.set_index("account_code")["value"].to_dict(), config.get("aliases", {}))
            accounts["2.02.01"] = accounts.get("2.02.01", 0.0) + float(lease_debt_accounts(df)["value"].sum())
            accounts["goodwill"] = cvm_goodwill(df)
            history.append(accounts)
        notes = {int(y): float(v) for y, v in goodwill_notes.get(config["ticker"], {}).get("values", {}).items()}
        fill_goodwill(history, notes, years[0])
        histories[config["ticker"]] = history
    return histories


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Mostra os valores sem gravar os configs.")
    args = parser.parse_args()

    configs = {p: json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONFIGS.glob("*.json"))}
    # Premissas já revisadas não são sobrescritas
    targets = {p: c for p, c in configs.items() if c.get("model") == "dcf" and not c.get("assumptions_reviewed", True)}
    last_year = max(c["year"] for c in targets.values())

    files = price_files()
    if not files:
        raise SystemExit("Sem preços da B3. Rode: python -m ingestion.prices")
    prices = pd.concat([pd.read_parquet(f, columns=["date", "ticker", "spec", "open", "high", "low", "close", "dist"])
                        for f in files], ignore_index=True)
    market_returns = weekly_returns(prices, MARKET_TICKER)
    rates = fetch_market_rates(PROJECTION_YEARS)
    rate_ratio = rates["us_10y"] / rates["br_10y"]
    print(f"Juros em {rates['date']}: curva {rates['risk_free_curve']}, perpetuidade {rates['risk_free_terminal']}, "
          f"EUA/Brasil 10a {rate_ratio:.3f}")

    dcf_configs = [c for c in configs.values() if c.get("model", "dcf") == "dcf"]
    histories = load_histories(dcf_configs, last_year)
    # Uma observação por empresa e ano: PETR3 e PETR4 contam uma vez
    pooled: dict[str, dict[str, list[float]]] = {}
    for c in dcf_configs:
        pooled.setdefault(SECTOR_OF[c["ticker"]], {})[c["entity_id"]] = yearly_growth(histories[c["ticker"]])
    sector_growth = {s: median(g for rows in by_id.values() for g in rows) for s, by_id in pooled.items()}
    for sector, growth in sorted(sector_growth.items()):
        print(f"{sector:22} {growth:.4f}  {sum(map(len, pooled[sector].values()))} observações")

    for path, config in targets.items():
        window = CYCLE_YEARS if config["ticker"] in CYCLICAL else RECENT_YEARS
        history = histories[config["ticker"]][-window:]
        assumptions = config["assumptions"]
        new = {
            "growth_rates": growth_path(
                sector_growth[SECTOR_OF[config["ticker"]]], assumptions["terminal_growth"],
                PROJECTION_YEARS,
            ),
            **calibrate(history),
            "beta": blume_beta(weekly_returns(prices, config["ticker"]), market_returns),
            "debt_weight": net_debt_weight(history[-1], float(config["market"]["market_cap"])),
            "credit_spread": credit_spread(history[-RECENT_YEARS:], rate_ratio),
        }
        print(f"{config['ticker']:7} {window}a  " + "  ".join(f"{k} {assumptions.get(k)} -> {v}" for k, v in new.items()))
        if not args.dry_run:
            for flat in ("risk_free_rate", "cost_of_debt_pre_tax"):
                assumptions.pop(flat, None)
            assumptions.update(new)
            assumptions["risk_free_curve"] = rates["risk_free_curve"]
            assumptions["risk_free_terminal"] = rates["risk_free_terminal"]
            assumptions["rates_date"] = rates["date"]
            config["sensitivity"]["wacc_grid"] = wacc_grid(assumptions)

    # Grava só depois de calibrar todos, para uma falha não deixar os configs pela metade
    if not args.dry_run:
        for path, config in targets.items():
            path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
