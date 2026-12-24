"""DCF reverso: o valor de uma premissa que iguala o valor justo ao preço, com as demais fixas."""
from __future__ import annotations

import math
from dataclasses import replace

from engine.dcf import DcfInput, run_dcf

MAX_WACC = 0.60
MIN_WACC_MINUS_G = 0.005


def fair_value(inp: DcfInput, **changes: float) -> float:
    return run_dcf(replace(inp, **changes))["fair_value_per_share"]


def implied_margin(inp: DcfInput, price: float) -> float:
    """Margem EBIT do último ano. O valor justo é linear nela, então a solução é exata."""
    at_zero, at_one = fair_value(inp, ebit_margin_target=0.0), fair_value(inp, ebit_margin_target=1.0)
    return (price - at_zero) / (at_one - at_zero)


def implied_turnover(inp: DcfInput, price: float) -> float | None:
    """Receita / capital. O valor justo é linear no inverso. None se nem crescer sem investir alcança o preço."""
    no_investment = fair_value(inp, sales_to_capital=math.inf)
    slope = fair_value(inp, sales_to_capital=1.0) - no_investment
    inverse = (price - no_investment) / slope if slope else 0.0
    return 1.0 / inverse if inverse > 0 else None


def implied_wacc(inp: DcfInput, price: float) -> float | None:
    """WACC da perpetuidade, deslocando junto o dos anos projetados. None se nenhum WACC alcança o preço."""
    low, high = inp.terminal_growth + MIN_WACC_MINUS_G, MAX_WACC
    if not fair_value(inp, wacc=low) >= price >= fair_value(inp, wacc=high):
        return None
    for _ in range(60):
        mid = (low + high) / 2.0
        if fair_value(inp, wacc=mid) >= price:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0
