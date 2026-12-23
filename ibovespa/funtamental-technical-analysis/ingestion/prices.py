from __future__ import annotations

import argparse
import os
import tempfile
import zipfile
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import requests

COTAHIST_URL = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A{year}.ZIP"
LOCAL_DIR = Path("data/processed")
RECORD_LEN = 247  # 245 caracteres + CRLF
CHUNK_BYTES = 50_000_000

# Abertura / fechamento anterior fora desta faixa em data-ex de ações indica desdobramento ou grupamento
SPLIT_BAND = (0.85, 1.18)
UNADJUSTED_GAP = 0.05


def _parse_records(raw: bytes) -> pd.DataFrame:
    """Lê registros de largura fixa do COTAHIST e mantém só o mercado à vista."""
    rec = np.frombuffer(raw, dtype=np.uint8).reshape(-1, RECORD_LEN)

    def field(rows: np.ndarray, start: int, end: int) -> np.ndarray:
        return np.ascontiguousarray(rows[:, start:end]).view(f"S{end - start}").ravel()

    rec = rec[(field(rec, 0, 2) == b"01") & (field(rec, 24, 27) == b"010")]
    quote_factor = field(rec, 210, 217).astype(np.int64)

    def price(start: int) -> np.ndarray:
        return field(rec, start, start + 13).astype(np.int64) / 100.0 / quote_factor

    return pd.DataFrame({
        "date": pd.to_datetime(field(rec, 2, 10).astype(str), format="%Y%m%d"),
        "ticker": np.char.strip(field(rec, 12, 24).astype(str)),
        "spec": np.char.strip(field(rec, 39, 49).astype(str)),
        "open": price(56),
        "high": price(69),
        "low": price(82),
        "close": price(108),
        "volume": field(rec, 170, 188).astype(np.int64) / 100.0,
        "dist": field(rec, 242, 245).astype(np.int64),
    })


def parse_cotahist(zip_path: Path) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    with zipfile.ZipFile(zip_path) as zf, zf.open(zf.namelist()[0]) as f:
        while lines := f.readlines(CHUNK_BYTES):
            # A B3 grava algumas linhas em UTF-8, com 2 bytes por acento, o que desalinha os campos
            fixed = [x if len(x) == RECORD_LEN else x.decode("utf-8").encode("latin1") for x in lines]
            frames.append(_parse_records(b"".join(fixed)))
    return pd.concat(frames, ignore_index=True).sort_values(["ticker", "date"], ignore_index=True)


def _shared_dir() -> Path | None:
    """Pasta de preços em $DATA, ou None se a variável não estiver definida."""
    data = os.environ.get("DATA")
    return Path(data) / "b3_cotahist" if data else None


def download_dir() -> Path:
    shared = _shared_dir()
    if shared is None:
        return LOCAL_DIR
    if not shared.parent.is_dir():
        raise SystemExit(f"$DATA não está acessível: {shared.parent}. Conecte o disco e rode de novo.")
    return shared


def fetch_b3_prices(year: int, out_dir: Path) -> Path:
    """Baixa o COTAHIST anual da B3 e salva os preços sem ajuste em Parquet."""
    out_path = out_dir / f"b3_cotahist_{year}.parquet"
    # Ano já encerrado quando foi baixado não muda mais
    if out_path.exists() and datetime.fromtimestamp(out_path.stat().st_mtime).year > year:
        return out_path

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = Path(tmp) / "cotahist.zip"
        with requests.get(COTAHIST_URL.format(year=year), stream=True, timeout=60) as resp:
            resp.raise_for_status()
            with zip_path.open("wb") as f:
                for chunk in resp.iter_content(1 << 20):
                    f.write(chunk)
        parse_cotahist(zip_path).to_parquet(out_path, index=False)
    return out_path


def _split_factor(ratio: float) -> float:
    """Aproxima a razão de preços pela proporção exata (0,337 -> 1/3; 14,8 -> 15)."""
    if ratio > 1.0:
        return float(round(ratio))
    if ratio < 0.2:
        return 1.0 / round(1.0 / ratio)
    return float(Fraction(ratio).limit_denominator(10))


def adjust_for_splits(prices: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """
    Ajusta o histórico de um ticker por desdobramento, grupamento e bonificação.

    Só considera datas em que a B3 mudou o número de distribuição e marcou ex-bonificação (B),
    ex-grupamento (G) ou ex-múltiplo (X). Quedas de mercado não passam nesse filtro.
    Proventos em dinheiro não são ajustados. Retorna também a lista de eventos.
    """
    df = prices.sort_values("date", ignore_index=True)
    df["close_raw"] = df["close"]
    ratio = df["open"] / df["close"].shift()
    ex_date = df["dist"].ne(df["dist"].shift()) & df["dist"].shift().notna()
    marker = df["spec"].str.extract(r"\s(E[A-Z]+)", expand=False).fillna("")
    is_share_event = marker.str.contains("[BGX]")

    events: list[dict] = []
    factor = pd.Series(1.0, index=df.index)
    for i in df.index[ex_date & (marker != "")]:
        r = float(ratio[i])
        adjusted = bool(is_share_event[i]) and not SPLIT_BAND[0] <= r <= SPLIT_BAND[1]
        if adjusted:
            factor.iloc[:i] *= _split_factor(r)
        elif abs(r - 1.0) < UNADJUSTED_GAP:
            continue
        events.append({
            "date": df["date"][i].strftime("%Y-%m-%d"),
            "marker": marker[i],
            "open_vs_prev_close": round(r, 4),
            "factor_applied": round(_split_factor(r), 6) if adjusted else None,
        })

    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].mul(factor, axis=0)
    return df, events


def price_files(local_dir: Path = LOCAL_DIR) -> list[Path]:
    """Usa os preços de $DATA. Sem eles (disco desconectado, por exemplo), usa a pasta local."""
    shared = _shared_dir()
    files = sorted(shared.glob("b3_cotahist_*.parquet")) if shared else []
    return files or sorted(local_dir.glob("b3_cotahist_*.parquet"))


def load_adjusted_prices(ticker: str, files: list[Path]) -> tuple[pd.DataFrame, list[dict]]:
    frames = [pd.read_parquet(f, filters=[("ticker", "==", ticker)]) for f in files]
    return adjust_for_splits(pd.concat(frames, ignore_index=True))


def main() -> None:
    this_year = date.today().year
    parser = argparse.ArgumentParser(description="Baixa preços históricos da B3 (COTAHIST) para $DATA/b3_cotahist.")
    parser.add_argument("--years", type=int, nargs="+", default=[this_year - 1, this_year])
    args = parser.parse_args()
    out_dir = download_dir()
    for year in args.years:
        path = fetch_b3_prices(year, out_dir)
        last = pd.read_parquet(path, columns=["date"])["date"].max()
        print(f"{path}: último pregão {last:%Y-%m-%d}")


if __name__ == "__main__":
    main()
