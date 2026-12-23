"""Tabela do DCF reverso para todos os configs DCF. Lê os snapshots gerados por run_valuation.py."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from engine.dcf import DcfInput
from engine.reverse_dcf import implied_margin, implied_turnover, implied_wacc
from scripts.calibrate_assumptions import CONFIGS, load_histories, yearly_ratios

OUT = Path("outputs/reverse_dcf.csv")


def classify(implied: float, target: float, best: float) -> str:
    """Compara a margem exigida pelo preço com a premissa e com a melhor margem anual da empresa."""
    if implied <= target:
        return "preço abaixo do modelo"
    if implied <= best:
        return "margem já atingida"
    if implied <= 1.5 * best:
        return "acima do recorde"
    return "muito acima do recorde"


def main() -> None:
    configs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONFIGS.glob("*.json"))]
    configs = [c for c in configs if c.get("model", "dcf") == "dcf"]
    histories = load_histories(configs, max(c["year"] for c in configs))
    rows = []
    for c in configs:
        snapshot = json.loads((Path(c["output_dir"]) / "valuation_snapshot.json").read_text(encoding="utf-8"))
        inp = DcfInput(**snapshot["dcf_input"])
        price = snapshot["price_comparison"]["current_price"]
        margins = [m for m, _ in map(yearly_ratios, histories[c["ticker"]]) if m is not None]
        margin = implied_margin(inp, price)
        after_tax_turnover = (1.0 - inp.tax_rate) * inp.sales_to_capital
        rows.append({
            "ticker": c["ticker"],
            "price": price,
            "fair_value": snapshot["dcf"]["fair_value_per_share"],
            "margin_last": margins[-1],
            "margin_target": inp.ebit_margin_target,
            "margin_best": max(margins),
            "margin_implied": margin,
            "turnover": inp.sales_to_capital,
            "turnover_implied": implied_turnover(inp, price),
            "wacc": inp.wacc,
            "wacc_implied": implied_wacc(inp, price),
            "roic_target": inp.ebit_margin_target * after_tax_turnover,
            "roic_implied": margin * after_tax_turnover,
            "diagnosis": classify(margin, inp.ebit_margin_target, max(margins)),
        })
    table = pd.DataFrame(rows)
    table = table.loc[(table["margin_implied"] / table["margin_best"]).sort_values().index].round(4)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))
    print(table["diagnosis"].value_counts().to_string())


if __name__ == "__main__":
    main()
