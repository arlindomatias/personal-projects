from dataclasses import dataclass, field
import numpy as np

# A margem chega ao alvo em até 5 anos, mesmo que a projeção seja mais longa
MARGIN_YEARS = 5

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
    minority_interest: float = 0.0
    # Participações em coligadas, pelo valor contábil. O resultado delas não entra em ebit_0
    investments: float = 0.0
    # Diferença entre o WACC de cada ano projetado e o WACC da perpetuidade (`wacc`)
    wacc_spreads: list[float] = field(default_factory=list)
    # Leva o patrimônio da data do balanço até a data do preço, pelo custo de capital próprio
    cost_of_equity: float = 0.0
    years_to_price: float = 0.0

def calc_wacc(rf: float, beta: float, erp: float, kd_pre_tax: float, tax: float, wd: float) -> float:
    ke = rf + beta * erp
    we = 1.0 - wd
    return we * ke + wd * kd_pre_tax * (1.0 - tax)

def wacc_by_term(assumptions: dict) -> tuple[float, list[float]]:
    """WACC da perpetuidade e diferença de cada ano projetado em relação a ele."""
    def wacc(rf: float, kd: float) -> float:
        return calc_wacc(
            rf=rf, beta=assumptions["beta"], erp=assumptions["equity_risk_premium"],
            kd_pre_tax=kd, tax=assumptions["tax_rate"], wd=assumptions["debt_weight"],
        )

    if "risk_free_curve" not in assumptions:
        return wacc(assumptions["risk_free_rate"], assumptions["cost_of_debt_pre_tax"]), []
    curve = assumptions["risk_free_curve"]
    if len(curve) != len(assumptions["growth_rates"]):
        raise ValueError("risk_free_curve e growth_rates precisam ter o mesmo número de anos.")
    spread = assumptions["credit_spread"]
    terminal = wacc(assumptions["risk_free_terminal"], assumptions["risk_free_terminal"] + spread)
    return terminal, [wacc(rf, rf + spread) - terminal for rf in curve]

def run_dcf(inp: DcfInput) -> dict:
    revs, fcffs, disc_fcffs = [], [], []
    prev_rev = inp.revenue_0
    prev_ebit = inp.ebit_0

    n = len(inp.growth_rates)
    margin_years = min(n, MARGIN_YEARS)
    spreads = inp.wacc_spreads or [0.0] * n
    df = 1.0
    for i, g in enumerate(inp.growth_rates, start=1):
        rev = prev_rev * (1.0 + g)
        # Convergência linear da margem EBIT até o alvo
        margin_i = (inp.ebit_0 / inp.revenue_0) + (inp.ebit_margin_target - inp.ebit_0 / inp.revenue_0) * min(1.0, i / margin_years)
        ebit = rev * margin_i
        nopat = ebit * (1.0 - inp.tax_rate)

        delta_rev = rev - prev_rev
        reinvestment = delta_rev / inp.sales_to_capital
        fcff = nopat - reinvestment

        df *= 1.0 + inp.wacc + spreads[i - 1]
        revs.append(rev)
        fcffs.append(fcff)
        disc_fcffs.append(fcff / df)

        prev_rev, prev_ebit = rev, ebit

    # Valor terminal: na perpetuidade o investimento novo rende o WACC, então crescer não cria nem destrói valor.
    # É o Gordon com reinvestimento g / WACC: NOPAT * (1 - g / WACC) / (WACC - g) = NOPAT / WACC
    tv = nopat * (1.0 + inp.terminal_growth) / inp.wacc
    pv_tv = tv / df

    ev = sum(disc_fcffs) + pv_tv
    equity_at_balance = ev + inp.cash + inp.investments - inp.debt - inp.minority_interest
    equity_value = equity_at_balance * (1.0 + inp.cost_of_equity) ** inp.years_to_price
    fair_value_per_share = equity_value / inp.shares

    return {
        "ev": ev,
        "pv_tv": pv_tv,
        "equity_value": equity_value,
        "equity_value_at_balance_date": equity_at_balance,
        "fair_value_per_share": fair_value_per_share,
        "tv_share_of_ev": pv_tv / ev if ev else 0.0,
    }