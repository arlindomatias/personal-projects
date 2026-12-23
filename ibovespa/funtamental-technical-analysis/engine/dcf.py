from dataclasses import dataclass
import numpy as np

@dataclass
class DcfInput:
    revenue_0: float
    ebit_0: float
    cash: float
    debt: float
    shares: float
    growth_rates: list[float]
    ebit_margin_target: float
    tax_rate: float
    sales_to_capital: float
    wacc: float
    terminal_growth: float

def calc_wacc(rf: float, beta: float, erp: float, kd_pre_tax: float, tax: float, wd: float) -> float:
    ke = rf + beta * erp
    we = 1.0 - wd
    return we * ke + wd * kd_pre_tax * (1.0 - tax)

def run_dcf(inp: DcfInput) -> dict:
    revs, fcffs, disc_fcffs = [], [], []
    prev_rev = inp.revenue_0
    prev_ebit = inp.ebit_0

    n = len(inp.growth_rates)
    for i, g in enumerate(inp.growth_rates, start=1):
        rev = prev_rev * (1.0 + g)
        # Convergência linear da margem EBIT até o alvo
        margin_i = (inp.ebit_0 / inp.revenue_0) + (inp.ebit_margin_target - inp.ebit_0 / inp.revenue_0) * (i / n)
        ebit = rev * margin_i
        nopat = ebit * (1.0 - inp.tax_rate)

        delta_rev = rev - prev_rev
        reinvestment = delta_rev / inp.sales_to_capital
        fcff = nopat - reinvestment

        df = (1.0 + inp.wacc) ** i
        revs.append(rev)
        fcffs.append(fcff)
        disc_fcffs.append(fcff / df)

        prev_rev, prev_ebit = rev, ebit

    # Valor terminal (Gordon Growth) sobre o FCFF do último ano projetado
    terminal_fcff = fcffs[-1] * (1.0 + inp.terminal_growth)
    tv = terminal_fcff / (inp.wacc - inp.terminal_growth)
    pv_tv = tv / ((1.0 + inp.wacc) ** n)

    ev = sum(disc_fcffs) + pv_tv
    equity_value = ev + inp.cash - inp.debt
    fair_value_per_share = equity_value / inp.shares

    return {
        "ev": ev,
        "pv_tv": pv_tv,
        "equity_value": equity_value,
        "fair_value_per_share": fair_value_per_share,
        "tv_share_of_ev": pv_tv / ev if ev else 0.0,
    }