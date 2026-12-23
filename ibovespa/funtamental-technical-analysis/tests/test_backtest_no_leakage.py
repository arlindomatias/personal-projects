from __future__ import annotations

import numpy as np
import pandas as pd

from engine.backtest import BacktestConfig, run_walk_forward_backtest


def _make_synthetic_ohlcv(n_days: int = 120) -> pd.DataFrame:
    """
    Gera dois ativos com retornos positivos após o dia 80:
    - AAA3: forte alta nos últimos dias (seria escolhido se houvesse vazamento)
    - BBB3: alta moderada, mas elegível mais cedo
    """
    dates = pd.bdate_range("2025-01-02", periods=n_days)
    rows: list[dict] = []

    for i, dt in enumerate(dates):
        # Crescimento suave até o dia 80
        aaa_px = 10.0 * (1.001 ** i)
        bbb_px = 10.0 * (1.0008 ** i)

        # Forte impulso tardio em AAA3 (só deve influenciar se elegível antes da janela)
        if i >= 80:
            aaa_px *= (1.015 ** (i - 79))
            bbb_px *= (1.002 ** (i - 79))

        rows.append({"date": dt, "ticker": "AAA3", "close": aaa_px, "volume": 1_000_000.0})
        rows.append({"date": dt, "ticker": "BBB3", "close": bbb_px, "volume": 1_000_000.0})

    return pd.DataFrame(rows)


def test_walk_forward_ignores_future_valuation_snapshots() -> None:
    ohlcv = _make_synthetic_ohlcv(n_days=140)
    rebal_cutoff = pd.Timestamp("2025-04-15")

    # Cenário A: AAA3 só passa a ter snapshot de valuation elegível DEPOIS do corte
    universe_future_only = pd.DataFrame([
        {"ticker": "BBB3", "available_date": "2025-01-02", "eligible": True},
        {"ticker": "AAA3", "available_date": "2025-06-20", "eligible": True},
    ])

    # Cenário B: AAA3 já tinha snapshot elegível desde o início (mesmo OHLCV)
    universe_known_early = pd.DataFrame([
        {"ticker": "BBB3", "available_date": "2025-01-02", "eligible": True},
        {"ticker": "AAA3", "available_date": "2025-01-02", "eligible": True},
    ])

    cfg = BacktestConfig(
        rebalance_freq="ME",
        min_train_periods=40,
        top_k=1,
        fee_bps=0.0,
        slippage_bps=0.0,
        vol_target_ann=None,
    )

    res_future = run_walk_forward_backtest(ohlcv, universe_future_only, config=cfg)
    res_early = run_walk_forward_backtest(ohlcv, universe_known_early, config=cfg)

    w_future = res_future["weights"]
    w_early = res_early["weights"]

    # Antes de AAA3 ter snapshot disponível, ele nunca deve receber peso
    pre_release_mask = w_future.index < pd.Timestamp("2025-06-20")
    assert (w_future.loc[pre_release_mask, "AAA3"] == 0.0).all()

    # No período em que o snapshot de AAA3 ainda era futuro no Cenário A,
    # os pesos precisam diferir do Cenário B (onde ele já era elegível)
    mid_dates = w_future.index[
        (w_future.index >= rebal_cutoff) & (w_future.index < pd.Timestamp("2025-06-20"))
    ]
    assert not np.allclose(w_future.loc[mid_dates].values, w_early.loc[mid_dates].values)

    # E após o primeiro rebalanceamento posterior à disponibilidade (2025-06-30),
    # o universo passa a coincidir
    post_release_dates = w_future.index[w_future.index >= pd.Timestamp("2025-06-30")]
    assert not post_release_dates.empty
    assert np.allclose(
        w_future.loc[post_release_dates].values,
        w_early.loc[post_release_dates].values,
    )


def test_walk_forward_blocks_all_weights_when_no_snapshot_available_yet() -> None:
    ohlcv = _make_synthetic_ohlcv(n_days=90)

    # Todos os snapshots têm available_date no futuro em relação à simulação
    universe_all_future = pd.DataFrame([
        {"ticker": "AAA3", "available_date": "2028-01-01", "eligible": True},
        {"ticker": "BBB3", "available_date": "2028-01-01", "eligible": True},
    ])

    cfg = BacktestConfig(
        rebalance_freq="ME",
        min_train_periods=20,
        top_k=2,
        fee_bps=5.0,
        slippage_bps=10.0,
        vol_target_ann=None,
    )

    res = run_walk_forward_backtest(ohlcv, universe_all_future, config=cfg)

    assert (res["weights"].values == 0.0).all()
    assert res["metrics"]["total_turnover"] == 0.0
    assert res["metrics"]["total_cost_drag_approx"] == 0.0
    assert np.allclose(res["equity_curve"].values, 1.0)