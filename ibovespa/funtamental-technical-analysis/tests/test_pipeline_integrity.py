from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.adapter import MarketSnapshot, PeerEntry, build_dcf_input_from_parquet, build_multiples_table
from engine.backtest import BacktestConfig, run_walk_forward_backtest
from engine.dcf import run_dcf
from engine.sensitivity import compute_implied_ev_ebitda
import run_valuation
from run_valuation import run_pipeline

ACCOUNTS = {
    "3.01": 1000.0,
    "3.05": 200.0,
    "1.01.01": 100.0,
    "2.01.04": 50.0,
    "2.02.01": 150.0,
    "2.03.09": 80.0,
    "6.01.01.02": 40.0,
}

ASSUMPTIONS = {
    "growth_rates": [0.05, 0.05],
    "ebit_margin_target": 0.20,
    "tax_rate": 0.30,
    "wacc": 0.15,
    "terminal_growth": 0.04,
}


def _write_parquet(path: Path, accounts: dict[str, float]) -> Path:
    pd.DataFrame([
        {
            "source": "CVM_DFP",
            "entity_id": "000001",
            "account_code": code,
            "period_end": "2024-12-31",
            "form": "DFP",
            "value": value,
            "currency": "BRL",
        }
        for code, value in accounts.items()
    ]).to_parquet(path, index=False)
    return path


def _config(tmp_path: Path, **extra) -> dict:
    _write_parquet(tmp_path / "cvm_dfp_2024_000001_normalized.parquet", ACCOUNTS)
    return {
        "ticker": "AAA3",
        "source": "CVM",
        "entity_id": "000001",
        "year": 2024,
        "period_end": "2024-12-31",
        "processed_dir": str(tmp_path),
        "output_dir": str(tmp_path / "out"),
        "market": {"market_cap": 1000.0, "shares": 100.0, "current_price": 10.0},
        "assumptions": ASSUMPTIONS,
        **extra,
    }


def _ohlcv(prices: np.ndarray) -> pd.DataFrame:
    dates = pd.bdate_range("2025-01-02", periods=len(prices))
    return pd.DataFrame({"date": dates, "ticker": "AAA3", "close": prices, "volume": 1.0})


def _extraction(quote: str) -> dict:
    return {
        "payload": {
            "ticker": "AAA3",
            "doc_type": "DFP",
            "fiscal_period": "2024",
            "metrics": [{
                "name": "backlog",
                "value": 10.0,
                "unit": "BRL",
                "period_label": "2024",
                "citation": {"doc_id": "d1", "page": 1, "section": "DRE", "quote": quote},
            }],
        },
        "chunks": [{"doc_id": "d1", "page": 1, "text": "A carteira de pedidos foi de 10 reais."}],
    }


def test_backtest_requires_available_date(tmp_path: Path) -> None:
    config = _config(tmp_path, backtest={"ohlcv_path": "unused.parquet"})
    with pytest.raises(ValueError, match="available_date"):
        run_pipeline(config)


@pytest.mark.parametrize(("price_ratio", "invested"), [(0.5, True), (0.98, False), (2.0, False)])
def test_pipeline_backtest_only_buys_undervalued(tmp_path: Path, price_ratio: float, invested: bool) -> None:
    fair_value = run_pipeline(_config(tmp_path))["dcf"]["fair_value_per_share"]
    ohlcv_path = tmp_path / "ohlcv.parquet"
    _ohlcv(np.full(140, fair_value * price_ratio)).to_parquet(ohlcv_path)

    snapshot = run_pipeline(_config(
        tmp_path,
        backtest={"ohlcv_path": str(ohlcv_path), "available_date": "2025-04-10"},
    ))

    assert snapshot["guardrails"]["can_publish_memo"] is True
    weights = pd.read_csv(tmp_path / "out" / "backtest_weights.csv", index_col="date")["AAA3"]
    assert (weights > 0).any() == invested
    assert (weights[weights.index <= "2025-04-10"] == 0).all()


def test_discount_uses_price_known_at_each_rebalance() -> None:
    prices = np.r_[np.full(80, 10.0), np.full(60, 30.0)]
    universe = pd.DataFrame([{
        "ticker": "AAA3", "available_date": "2025-01-02", "eligible": True, "fair_value_per_share": 20.0,
    }])
    res = run_walk_forward_backtest(_ohlcv(prices), universe, BacktestConfig(min_train_periods=40))

    weights = res["weights"]["AAA3"]
    assert weights.iloc[:80].max() > 0
    assert weights.iloc[-1] == 0


@pytest.mark.parametrize(
    ("quote", "blocked"),
    [("carteira de pedidos foi de 10 reais", False), ("carteira de pedidos foi de 99 reais", True)],
)
def test_rejected_citation_blocks_memo(tmp_path: Path, quote: str, blocked: bool) -> None:
    snapshot = run_pipeline(_config(tmp_path, extraction=_extraction(quote)))
    assert snapshot["reconciliation"]["citation_check"]["rejected_count"] == int(blocked)
    assert snapshot["reconciliation"]["has_blocking_errors"] is blocked
    assert snapshot["guardrails"]["can_publish_memo"] is not blocked


def test_minority_interest_is_deducted_from_equity(tmp_path: Path) -> None:
    market = MarketSnapshot(entity_id="000001", market_cap=1000.0, shares=100.0)
    without = {k: v for k, v in ACCOUNTS.items() if k != "2.03.09"}
    inp, audit = build_dcf_input_from_parquet(
        _write_parquet(tmp_path / "a.parquet", ACCOUNTS), "000001", market, ASSUMPTIONS
    )
    base, _ = build_dcf_input_from_parquet(
        _write_parquet(tmp_path / "b.parquet", without), "000001", market, ASSUMPTIONS
    )

    out = run_dcf(inp)
    assert audit["minority_interest"] == 80.0
    assert base.minority_interest == 0.0
    assert run_dcf(base)["fair_value_per_share"] - out["fair_value_per_share"] == pytest.approx(0.8)

    table = build_multiples_table("AAA3", inp, audit, market, [PeerEntry("BBB3", ev=500.0, market_cap=400.0, ebitda=100.0)])
    # EV = 1000 + (200 - 100) + 80; preço implícito = (5 * 240 - 100 - 80) / 100
    assert table.loc[0, "ev"] == pytest.approx(1180.0)
    assert table["implied_px_ev_ebitda"].iloc[-1] == pytest.approx(10.2)
    implied = compute_implied_ev_ebitda(out, inp, 240.0, 5.0)
    assert implied["implied_price_at_peer_median"] == pytest.approx(10.2)


def test_short_term_investments_count_as_cash(tmp_path: Path) -> None:
    market = MarketSnapshot(entity_id="000001", market_cap=1000.0, shares=100.0)
    base, base_audit = build_dcf_input_from_parquet(
        _write_parquet(tmp_path / "a.parquet", ACCOUNTS), "000001", market, ASSUMPTIONS
    )
    inp, audit = build_dcf_input_from_parquet(
        _write_parquet(tmp_path / "b.parquet", {**ACCOUNTS, "1.01.02": 60.0}), "000001", market, ASSUMPTIONS
    )

    assert (base.cash, base_audit["short_term_investments"]) == (100.0, 0.0)
    assert (inp.cash, audit["short_term_investments"]) == (160.0, 60.0)
    assert run_dcf(inp)["fair_value_per_share"] - run_dcf(base)["fair_value_per_share"] == pytest.approx(0.6)


def test_memo_prompt_explains_citation_block(tmp_path: Path) -> None:
    snapshot = run_pipeline(_config(tmp_path, extraction=_extraction("carteira de pedidos foi de 99 reais")))
    assert snapshot["guardrails"]["error_count"] == 1
    assert "CITATION_REJECTED" in (tmp_path / "out" / "memo_prompt.txt").read_text(encoding="utf-8")


def test_outputs_have_no_nan_without_peers(tmp_path: Path) -> None:
    snapshot = run_pipeline(_config(tmp_path))
    assert snapshot["multiples_comparison"]["peer_median_ev_ebitda"] is None
    for name in ("valuation_snapshot.json", "memo_prompt.txt"):
        assert "NaN" not in (tmp_path / "out" / name).read_text(encoding="utf-8")


def test_snapshot_hash_tracks_data_and_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path)
    base = run_pipeline(config)["snapshot_hash"]
    assert run_pipeline(config)["snapshot_hash"] == base

    extra = tmp_path / "extra.py"
    extra.write_text("x = 1\n")
    with monkeypatch.context() as m:
        m.setattr(run_valuation, "_code_files", lambda: [extra])
        assert run_pipeline(config)["snapshot_hash"] != base

    _write_parquet(tmp_path / "cvm_dfp_2024_000001_normalized.parquet", {**ACCOUNTS, "3.05": 210.0})
    assert run_pipeline(config)["snapshot_hash"] != base


def test_universe_records_require_fair_value(tmp_path: Path) -> None:
    backtest = {
        "ohlcv_path": "unused.parquet",
        "available_date": "2025-04-10",
        "universe_records": [{"ticker": "BBB3", "available_date": "2025-04-10", "eligible": True}],
    }
    with pytest.raises(ValueError, match="fair_value_per_share"):
        run_pipeline(_config(tmp_path, backtest=backtest))


def test_discount_uses_raw_close_when_available() -> None:
    ohlcv = _ohlcv(np.full(140, 10.0)).assign(close_raw=30.0)
    universe = pd.DataFrame([{
        "ticker": "AAA3", "available_date": "2025-01-02", "eligible": True, "fair_value_per_share": 20.0,
    }])
    res = run_walk_forward_backtest(ohlcv, universe, BacktestConfig(min_train_periods=40))
    assert res["weights"]["AAA3"].max() == 0
