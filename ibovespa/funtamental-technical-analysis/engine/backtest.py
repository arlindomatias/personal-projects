from __future__ import annotations

from dataclasses import asdict, dataclass
import numpy as np
import pandas as pd


@dataclass
class BacktestConfig:
    rebalance_freq: str = "ME"        # "W", "ME", "QE"
    min_train_periods: int = 63
    top_k: int = 5                    # Máximo de ativos por janela
    fee_bps: float = 5.0              # Corretagem/emolumentos (0.05% por lado)
    slippage_bps: float = 10.0        # Derrapagem estimada (0.10% por lado)
    vol_target_ann: float | None = 0.18
    trading_days: int = 252
    min_upside: float = 0.05          # Mesma banda de "subavaliada" do pipeline


def build_stationary_technical_features(ohlcv: pd.DataFrame) -> pd.DataFrame:
    """
    Espera DataFrame com colunas: ['date', 'ticker', 'close', 'volume'].
    'close_raw' (opcional) é o preço sem ajuste, usado só no filtro de desconto.
    Calcula features sem vazamento temporal (apenas passado do próprio ticker).
    """
    df = ohlcv.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["ticker", "date"]).reset_index(drop=True)

    g = df.groupby("ticker", group_keys=False)
    df["ret_1d"] = g["close"].pct_change()
    df["log_ret"] = np.log1p(df["ret_1d"])
    df["mom_21d"] = g["close"].pct_change(21)
    df["mom_63d"] = g["close"].pct_change(63)
    df["vol_21d"] = g["ret_1d"].transform(lambda s: s.rolling(21).std()) * np.sqrt(252)

    rolling_max = g["close"].transform(lambda s: s.rolling(63, min_periods=1).max())
    df["drawdown_63d"] = (df["close"] / rolling_max) - 1.0

    # Score técnico simples (pode ser substituído por previsão de GBDT treinado no walk-forward)
    df["tech_score"] = (
        0.5 * df["mom_63d"].fillna(0.0)
        + 0.3 * df["mom_21d"].fillna(0.0)
        - 0.2 * df["vol_21d"].fillna(0.0)
    )
    return df


def _eligible_universe_at_date(
    valuation_universe: pd.DataFrame,
    as_of_date: pd.Timestamp,
    closes: pd.Series,
    min_upside: float,
) -> set[str]:
    """
    Espera colunas: ['ticker', 'available_date', 'eligible'] e, opcionalmente, 'fair_value_per_share'.
    Retorna o último estado de elegibilidade conhecido até as_of_date.
    Com valor justo informado, exige upside mínimo sobre o fechamento da própria data.
    """
    u = valuation_universe.copy()
    u["available_date"] = pd.to_datetime(u["available_date"])
    u = u[u["available_date"] <= as_of_date]
    if u.empty:
        return set()
    latest = u.sort_values("available_date").drop_duplicates("ticker", keep="last")
    latest = latest[latest["eligible"].astype(bool)]
    if "fair_value_per_share" in latest.columns:
        fair_value = latest["fair_value_per_share"].astype(float)
        upside = fair_value / latest["ticker"].map(closes) - 1.0
        latest = latest[fair_value.isna() | (upside > min_upside)]
    return set(latest["ticker"])


def run_walk_forward_backtest(
    ohlcv: pd.DataFrame,
    valuation_universe: pd.DataFrame,
    config: BacktestConfig | None = None,
) -> dict:
    """
    Executa backtest walk-forward combinando filtro fundamental (valuation)
    com ranking técnico e custos de transação por turnover.
    """
    cfg = config or BacktestConfig()
    feat = build_stationary_technical_features(ohlcv)

    prices = feat.pivot(index="date", columns="ticker", values="close").sort_index()
    raw_col = "close_raw" if "close_raw" in feat.columns else "close"
    raw_prices = feat.pivot(index="date", columns="ticker", values=raw_col).reindex(prices.index)
    rets = prices.pct_change().fillna(0.0)
    scores = feat.pivot(index="date", columns="ticker", values="tech_score").reindex(prices.index)
    vols = feat.pivot(index="date", columns="ticker", values="vol_21d").reindex(prices.index)

    dates = prices.index
    rebal_dates = set(
        pd.Series(dates, index=dates).resample(cfg.rebalance_freq).last().dropna()
    )

    weights = pd.DataFrame(0.0, index=dates, columns=prices.columns)
    current_w = pd.Series(0.0, index=prices.columns)
    turnover_series = pd.Series(0.0, index=dates)

    cost_rate = (cfg.fee_bps + cfg.slippage_bps) / 10_000.0

    for i, dt in enumerate(dates):
        if i >= cfg.min_train_periods and dt in rebal_dates:
            # Usa sinal observado até o pregão anterior (i-1) para evitar look-ahead
            prev_dt = dates[i - 1]
            eligible = _eligible_universe_at_date(
                valuation_universe, prev_dt, raw_prices.loc[prev_dt], cfg.min_upside
            )

            valid_scores = scores.loc[prev_dt]
            valid_scores = valid_scores[valid_scores.index.isin(eligible)].dropna()

            target_w = pd.Series(0.0, index=prices.columns)
            if not valid_scores.empty:
                selected = valid_scores.sort_values(ascending=False).head(cfg.top_k).index
                if cfg.vol_target_ann:
                    inv_vol = 1.0 / vols.loc[prev_dt, selected].replace(0, np.nan).fillna(0.25)
                    raw_w = inv_vol / inv_vol.sum()
                    # Escala conservadora para não alavancar além de 100% bruto
                    port_vol_est = float(vols.loc[prev_dt, selected].mean() or 0.25)
                    scale = min(1.0, cfg.vol_target_ann / max(port_vol_est, 1e-6))
                    target_w.loc[selected] = raw_w * scale
                else:
                    target_w.loc[selected] = 1.0 / len(selected)

            delta_w = (target_w - current_w).abs().sum()
            turnover_series.loc[dt] = float(delta_w)
            current_w = target_w

        weights.loc[dt] = current_w

    # Retorno bruto em t usando peso definido até t-1 (deslocamento explícito)
    lagged_w = weights.shift(1).fillna(0.0)
    gross_ret = (lagged_w * rets).sum(axis=1)
    tx_cost = turnover_series * cost_rate
    net_ret = gross_ret - tx_cost

    equity_curve = (1.0 + net_ret).cumprod()
    peak = equity_curve.cummax()
    drawdown = (equity_curve / peak) - 1.0

    ann_ret = float(equity_curve.iloc[-1] ** (cfg.trading_days / max(len(dates), 1)) - 1.0)
    ann_vol = float(net_ret.std() * np.sqrt(cfg.trading_days))
    sharpe = float((net_ret.mean() * cfg.trading_days) / ann_vol) if ann_vol > 0 else 0.0

    return {
        "metrics": {
            "cagr": ann_ret,
            "ann_vol": ann_vol,
            "sharpe": sharpe,
            "max_drawdown": float(drawdown.min()),
            "total_turnover": float(turnover_series.sum()),
            "total_cost_drag_approx": float(tx_cost.sum()),
            "eligible_windows_evaluated": int((turnover_series > 0).sum()),
        },
        "equity_curve": equity_curve,
        "daily_net_returns": net_ret,
        "weights": weights,
        "config": asdict(cfg),
    }