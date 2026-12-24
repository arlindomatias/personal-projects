from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.backtest import build_stationary_technical_features
from engine.technical import compute_technical_snapshot
from ingestion.prices import LOCAL_DIR, adjust_for_splits, download_dir, parse_cotahist, price_files
from llm.memo import build_memo_prompt


def _record(day: str, ticker: str, spec: str, close: float, dist: int, market: str = "010") -> str:
    line = [" "] * 245
    px = f"{round(close * 100):013d}"
    for start, text in [
        (0, "01"), (2, day), (10, "02"), (12, ticker.ljust(12)), (24, market), (39, spec.ljust(10)),
        (56, px), (69, px), (82, px), (108, px), (170, f"{100_000:018d}"), (210, "0000001"), (242, f"{dist:03d}"),
    ]:
        line[start:start + len(text)] = text
    return "".join(line) + "\r\n"


def _prices(closes: list[float], specs: dict[int, str] | None = None) -> pd.DataFrame:
    """Cada marcação em specs inicia uma nova distribuição naquele índice."""
    specs = specs or {}
    dist = np.cumsum([i in specs for i in range(len(closes))]) + 100
    return pd.DataFrame({
        "date": pd.bdate_range("2025-01-02", periods=len(closes)),
        "spec": [specs.get(i, "ON      NM") for i in range(len(closes))],
        "open": closes, "high": closes, "low": closes, "close": closes,
        "volume": 1000.0, "dist": dist,
    })


def test_parse_cotahist_keeps_only_spot_market(tmp_path: Path) -> None:
    path = tmp_path / "c.zip"
    header, trailer = "00COTAHIST".ljust(245) + "\r\n", "99COTAHIST".ljust(245) + "\r\n"
    # Linha em UTF-8 no meio do arquivo: 248 bytes em vez de 247
    utf8_row = _record("20250102", "FR0T5L", "NIPNA", 5.0, 100, market="017").replace("NIPNA", "NIPNÂ")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("COTAHIST.TXT", header + utf8_row + _record("20250103", "AAA3", "ON  EB  NM", 12.34, 101)
                    + _record("20250102", "AAA3", "ON      NM", 24.0, 100)
                    + _record("20250102", "AAAA120", "ON", 1.0, 100, market="070") + trailer)
    df = parse_cotahist(path)
    assert df["ticker"].tolist() == ["AAA3", "AAA3"]
    assert df["close"].tolist() == [24.0, 12.34]
    assert df["volume"].iloc[0] == 1000.0
    assert df["dist"].tolist() == [100, 101]
    assert df["spec"].iloc[1] == "ON  EB  NM"


@pytest.mark.parametrize(
    ("before", "after", "spec", "factor"),
    [(167.0, 33.4, "ON  EB  NM", 0.2), (40.99, 13.8, "ON  EB  NM", 1 / 3), (2.7, 40.0, "ON  EG  NM", 15.0)],
)
def test_splits_and_reverse_splits_are_adjusted(before: float, after: float, spec: str, factor: float) -> None:
    df, events = adjust_for_splits(_prices([before, before, after, after], {2: spec}))
    assert df["close"].iloc[:2].tolist() == pytest.approx([before * factor] * 2)
    assert df["close"].iloc[2:].tolist() == [after, after]
    assert df["close_raw"].tolist() == [before, before, after, after]
    assert events[0]["factor_applied"] == pytest.approx(factor, abs=1e-6)


def test_market_crash_and_dividends_are_not_treated_as_splits() -> None:
    # Índice 2: queda de 50% sem data-ex. Índice 4: queda de 10% em data-ex de dividendo.
    closes = [20.0, 20.0, 10.0, 10.0, 9.0]
    df, events = adjust_for_splits(_prices(closes, {4: "ON  ED  NM"}))
    assert df["close"].tolist() == closes
    assert [(e["marker"], e["factor_applied"]) for e in events] == [("ED", None)]


def test_technical_snapshot_trends_and_extremes() -> None:
    up = compute_technical_snapshot(_prices(list(np.linspace(10, 40, 300))), [])
    assert up["trend"] == "alta"
    assert up["rsi_14"] == pytest.approx(100.0)
    assert up["rsi_zone"] == "sobrecomprado"
    assert up["drawdown_252d_pct"] == 0.0
    assert up["volume_21d_vs_63d"] == pytest.approx(1.0)

    closes = list(np.linspace(40, 10, 300))
    down = compute_technical_snapshot(_prices(closes), [])
    assert down["trend"] == "baixa"
    assert down["rsi_zone"] == "sobrevendido"
    assert down["sma_50"] == pytest.approx(np.mean(closes[-50:]))
    assert down["momentum_63d_pct"] == pytest.approx((closes[-1] / closes[-64] - 1) * 100)
    assert down["drawdown_252d_pct"] == pytest.approx((closes[-1] / closes[-252] - 1) * 100)


def test_short_history_has_no_trend() -> None:
    snap = compute_technical_snapshot(_prices([10.0, 11.0] * 30), [])
    assert snap["trend"] == "indisponível"
    assert np.isnan(snap["sma_200"])


def test_backtest_drawdown_uses_63_sessions() -> None:
    closes = [100.0] + [50.0] * 70
    df = _prices(closes).assign(ticker="AAA3")
    assert build_stationary_technical_features(df)["drawdown_63d"].iloc[-1] == 0.0


def test_memo_includes_technical_context() -> None:
    memo = build_memo_prompt("AAA3", {}, {}, {}, technical={"available": True, "trend": "alta"})
    assert '"trend": "alta"' in memo
    assert "Contexto Técnico" in memo


def test_prices_use_shared_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    local = tmp_path / "local"
    local.mkdir()
    (local / "b3_cotahist_2025.parquet").touch()
    assert download_dir() == LOCAL_DIR

    # Disco desconectado: download falha, leitura usa a pasta local
    monkeypatch.setenv("DATA", str(tmp_path / "disk"))
    with pytest.raises(SystemExit, match="não está acessível"):
        download_dir()
    assert price_files(local) == [local / "b3_cotahist_2025.parquet"]

    shared = tmp_path / "disk" / "b3_cotahist"
    shared.mkdir(parents=True)
    (shared / "b3_cotahist_2026.parquet").touch()
    assert download_dir() == shared
    assert price_files(local) == [shared / "b3_cotahist_2026.parquet"]
