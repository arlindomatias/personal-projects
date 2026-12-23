from __future__ import annotations

from dataclasses import replace
import numpy as np
import pandas as pd

from engine.dcf import DcfInput, run_dcf


def compute_implied_ev_ebitda(
    dcf_out: dict,
    dcf_input: DcfInput,
    ebitda_base: float,
    peer_median_ev_ebitda: float | None = None,
) -> dict:
    """
    Calcula o EV/EBITDA implícito a partir do EV obtido no DCF
    e compara com a mediana de pares (quando disponível).
    """
    if ebitda_base is None or ebitda_base <= 0:
        raise ValueError("ebitda_base deve ser positivo para calcular EV/EBITDA implícito.")

    ev = float(dcf_out["ev"])
    implied_multiple = ev / float(ebitda_base)

    # EV implícito caso o ativo precificasse exatamente pela mediana de pares
    implied_ev_at_peers = (
        float(peer_median_ev_ebitda) * float(ebitda_base)
        if (peer_median_ev_ebitda is not None and not np.isnan(peer_median_ev_ebitda))
        else np.nan
    )
    implied_eq_at_peers = (
        implied_ev_at_peers + dcf_input.cash + dcf_input.investments - dcf_input.debt - dcf_input.minority_interest
        if not np.isnan(implied_ev_at_peers)
        else np.nan
    )
    implied_px_at_peers = (
        implied_eq_at_peers / dcf_input.shares
        if (not np.isnan(implied_eq_at_peers) and dcf_input.shares)
        else np.nan
    )

    spread_vs_peers_pct = (
        ((implied_multiple / float(peer_median_ev_ebitda)) - 1.0) * 100.0
        if (peer_median_ev_ebitda and not np.isnan(peer_median_ev_ebitda))
        else np.nan
    )

    return {
        "dcf_ev": ev,
        "ebitda_base": float(ebitda_base),
        "implied_ev_ebitda": implied_multiple,
        "peer_median_ev_ebitda": float(peer_median_ev_ebitda) if peer_median_ev_ebitda is not None else np.nan,
        "spread_vs_peers_pct": spread_vs_peers_pct,
        "implied_price_at_peer_median": implied_px_at_peers,
    }


def sensitivity_wacc_vs_g(
    base_input: DcfInput,
    wacc_grid: list[float],
    g_grid: list[float],
    ebitda_base: float | None = None,
    metric: str = "fair_value_per_share",
) -> pd.DataFrame:
    """
    Gera matriz de sensibilidade (linhas = WACC, colunas = g).

    metric:
      - "fair_value_per_share": preço justo por ação do DCF
      - "implied_ev_ebitda": EV/EBITDA implícito (exige ebitda_base > 0)
      - "tv_share_of_ev": peso do Valor Terminal no EV (0 a 1)
    """
    if metric == "implied_ev_ebitda" and (ebitda_base is None or ebitda_base <= 0):
        raise ValueError("Informe ebitda_base > 0 para metric='implied_ev_ebitda'.")

    matrix = np.full((len(wacc_grid), len(g_grid)), np.nan, dtype=float)

    for i, wacc in enumerate(wacc_grid):
        for j, g in enumerate(g_grid):
            if wacc <= g:
                # Premissa inválida para Gordon Growth: deixa NaN explicitamente
                continue

            trial = replace(base_input, wacc=float(wacc), terminal_growth=float(g))
            out = run_dcf(trial)

            if metric == "fair_value_per_share":
                matrix[i, j] = float(out["fair_value_per_share"])
            elif metric == "tv_share_of_ev":
                matrix[i, j] = float(out["tv_share_of_ev"])
            elif metric == "implied_ev_ebitda":
                matrix[i, j] = float(out["ev"]) / float(ebitda_base)
            else:
                raise ValueError(f"Métrica não suportada: {metric}")

    df = pd.DataFrame(
        matrix,
        index=[f"WACC {w*100:.1f}%" for w in wacc_grid],
        columns=[f"g {g*100:.1f}%" for g in g_grid],
    )
    df.index.name = "wacc_vs_g"
    return df