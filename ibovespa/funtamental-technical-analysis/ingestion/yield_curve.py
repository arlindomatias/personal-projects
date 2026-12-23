"""Juros por prazo: Tesouro Direto (curva em BRL), Focus (inflação) e Treasury (juros dos EUA)."""
from __future__ import annotations

import io

import pandas as pd
import requests

TESOURO_URL = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3"
    "/resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"
)
FOCUS_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"
    "?$top=1&$filter=Indicador%20eq%20'IPCA'%20and%20baseCalculo%20eq%200"
    "&$orderby=Data%20desc,DataReferencia%20desc&$format=json&$select=Data,DataReferencia,Mediana"
)
US_TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"
    "/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
)


def latest_rates(bonds: pd.DataFrame, kind: str) -> pd.Series:
    """Taxas mais recentes de um tipo de título, indexadas pelo prazo em anos."""
    df = bonds[bonds["Tipo Titulo"] == kind]
    df = df[df["Data Base"] == df["Data Base"].max()]
    years = (df["Data Vencimento"] - df["Data Base"]).dt.days / 365.25
    return pd.Series((df["Taxa Compra Manha"] / 100).to_numpy(), index=years.to_numpy()).sort_index()


def rate_at(rates: pd.Series, term: float) -> float:
    """Interpolação linear da taxa à vista. Fora da curva, repete a ponta."""
    below, above = rates[rates.index <= term], rates[rates.index >= term]
    if below.empty:
        return float(rates.iloc[0])
    if above.empty:
        return float(rates.iloc[-1])
    x0, x1 = below.index[-1], above.index[0]
    if x0 == x1:
        return float(below.iloc[-1])
    return float(below.iloc[-1] + (above.iloc[0] - below.iloc[-1]) * (term - x0) / (x1 - x0))


def forward_rates(rates: pd.Series, years: int) -> list[float]:
    """Taxa a termo de cada ano: a que desconta do fim do ano t ao fim do ano t-1."""
    growth = [1.0] + [(1.0 + rate_at(rates, t)) ** t for t in range(1, years + 1)]
    return [round(growth[t] / growth[t - 1] - 1.0, 4) for t in range(1, years + 1)]


def nominal_curve(zero: pd.Series, coupon: pd.Series) -> pd.Series:
    """Prefixado sem cupom até o prazo mais longo dele; depois, a taxa do Prefixado com cupom."""
    return pd.concat([zero, coupon[coupon.index > zero.index[-1]]])


def terminal_rate(real_rates: pd.Series, long_inflation: float) -> float:
    """Juro nominal da perpetuidade: IPCA+ mais longo composto com a inflação esperada de longo prazo."""
    return round((1.0 + float(real_rates.iloc[-1])) * (1.0 + long_inflation) - 1.0, 4)


def _get(url: str) -> requests.Response:
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    return resp


def fetch_market_rates(years: int) -> dict:
    bonds = pd.read_csv(io.BytesIO(_get(TESOURO_URL).content), sep=";", decimal=",", encoding="latin1")
    for col in ("Data Vencimento", "Data Base"):
        bonds[col] = pd.to_datetime(bonds[col], format="%d/%m/%Y")
    focus = _get(FOCUS_URL).json()["value"][0]
    date = bonds["Data Base"].max()
    us = pd.read_csv(io.BytesIO(_get(US_TREASURY_URL.format(year=date.year)).content))
    curve = nominal_curve(
        latest_rates(bonds, "Tesouro Prefixado"), latest_rates(bonds, "Tesouro Prefixado com Juros Semestrais")
    )
    return {
        "date": date.strftime("%Y-%m-%d"),
        "risk_free_curve": forward_rates(curve, years),
        "risk_free_terminal": terminal_rate(latest_rates(bonds, "Tesouro IPCA+"), focus["Mediana"] / 100),
        "br_10y": rate_at(curve, 10.0),
        "us_10y": float(us["10 Yr"].iloc[0]) / 100,
    }
