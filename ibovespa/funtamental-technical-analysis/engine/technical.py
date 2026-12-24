from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252
RSI_PERIOD = 14


def _rsi(close: pd.Series) -> pd.Series:
    """RSI com suavização de Wilder."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / RSI_PERIOD, adjust=False, min_periods=RSI_PERIOD).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / RSI_PERIOD, adjust=False, min_periods=RSI_PERIOD).mean()
    return 100.0 * gain / (gain + loss)


def _trend(close: float, sma_50: float, sma_200: float) -> str:
    if np.isnan(sma_200):
        return "indisponível"
    if close > sma_50 > sma_200:
        return "alta"
    if close < sma_50 < sma_200:
        return "baixa"
    return "indefinida"


def _rsi_zone(rsi: float) -> str:
    if np.isnan(rsi):
        return "indisponível"
    if rsi >= 70:
        return "sobrecomprado"
    if rsi <= 30:
        return "sobrevendido"
    return "neutro"


def compute_technical_snapshot(prices: pd.DataFrame, events: list[dict]) -> dict:
    """
    Leitura técnica no último pregão. Espera 'date', 'close' (ajustado) e 'volume' (financeiro).
    Indicadores sem histórico suficiente ficam NaN.
    """
    df = prices.sort_values("date")
    close = df["close"]
    last = float(close.iloc[-1])
    window = close.tail(TRADING_DAYS)
    window_start = df["date"].iloc[-len(window)].strftime("%Y-%m-%d")

    sma_50 = float(close.rolling(50).mean().iloc[-1])
    sma_200 = float(close.rolling(200).mean().iloc[-1])
    rsi = float(_rsi(close).iloc[-1])
    volume_21 = float(df["volume"].rolling(21).mean().iloc[-1])
    volume_63 = float(df["volume"].rolling(63).mean().iloc[-1])

    return {
        "available": True,
        "as_of": df["date"].iloc[-1].strftime("%Y-%m-%d"),
        "sessions": len(df),
        "close": last,
        "trend": _trend(last, sma_50, sma_200),
        "sma_50": sma_50,
        "sma_200": sma_200,
        "momentum_21d_pct": float(close.pct_change(21).iloc[-1]) * 100.0,
        "momentum_63d_pct": float(close.pct_change(63).iloc[-1]) * 100.0,
        "momentum_252d_pct": float(close.pct_change(TRADING_DAYS).iloc[-1]) * 100.0,
        "rsi_14": rsi,
        "rsi_zone": _rsi_zone(rsi),
        "volatility_21d_ann_pct": float(close.pct_change().rolling(21).std().iloc[-1] * np.sqrt(TRADING_DAYS)) * 100.0,
        "high_252d": float(window.max()),
        "low_252d": float(window.min()),
        "drawdown_252d_pct": (last / float(window.max()) - 1.0) * 100.0,
        "avg_volume_21d_brl": volume_21,
        "volume_21d_vs_63d": volume_21 / volume_63,
        "cash_dividends_adjusted": False,
        "events_252d": [e for e in events if e["date"] >= window_start],
    }
