from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal
import math

Severity = Literal["info", "warning", "error"]


@dataclass
class ValuationAlert:
    code: str
    severity: Severity
    message: str
    observed: float | None = None
    threshold: float | None = None
    suggested_check: str = ""


@dataclass
class GuardrailConfig:
    min_wacc_minus_g: float = 0.015          # Ex.: spread mínimo de 1,5 p.p.
    tv_share_warn: float = 0.70              # Peso do VT no EV acima de 70%
    tv_share_error: float = 0.85             # Peso do VT no EV acima de 85%
    implied_mult_warn_ratio: float = 0.40    # Divergência relativa >= 40% vs pares
    implied_mult_error_ratio: float = 0.80   # Divergência relativa >= 80% vs pares
    max_terminal_growth_brl: float = 0.065   # Teto prudencial para g nominal em BRL
    max_terminal_growth_usd: float = 0.040   # Teto prudencial para g nominal em USD
    min_implied_price: float = 0.0


def _is_finite(val: float | None) -> bool:
    return val is not None and isinstance(val, (int, float)) and math.isfinite(val)


def evaluate_valuation_guardrails(
    *,
    wacc: float,
    terminal_growth: float,
    tv_share_of_ev: float,
    fair_value_per_share: float,
    currency: str = "BRL",
    implied_ev_ebitda: float | None = None,
    peer_median_ev_ebitda: float | None = None,
    config: GuardrailConfig | None = None,
) -> dict:
    """
    Valida premissas e saídas do DCF + múltiplos e retorna um payload
    estruturado para injetar no prompt do LLM (sem deixar o modelo mascarar falhas).
    """
    cfg = config or GuardrailConfig()
    alerts: list[ValuationAlert] = []

    # 1. WACC vs g (matemática e spread mínimo)
    spread = wacc - terminal_growth
    if terminal_growth >= wacc:
        alerts.append(
            ValuationAlert(
                code="WACC_LE_G",
                severity="error",
                message="Taxa de crescimento terminal (g) é maior ou igual ao WACC; perpetuidade inválida.",
                observed=terminal_growth,
                threshold=wacc,
                suggested_check="Ajustar g ou revisar premissas de risco/estrutura de capital do WACC.",
            )
        )
    elif spread < cfg.min_wacc_minus_g:
        alerts.append(
            ValuationAlert(
                code="WACC_G_SPREAD_TIGHT",
                severity="warning",
                message="Spread (WACC - g) muito estreito; valor terminal fica excessivamente sensível.",
                observed=spread,
                threshold=cfg.min_wacc_minus_g,
                suggested_check="Inspecionar matriz de sensibilidade WACC x g e justificar perpetuidade.",
            )
        )

    # 2. Teto prudencial de g por moeda
    g_cap = cfg.max_terminal_growth_usd if currency.upper() == "USD" else cfg.max_terminal_growth_brl
    if terminal_growth > g_cap:
        alerts.append(
            ValuationAlert(
                code="TERMINAL_G_HIGH",
                severity="warning",
                message=f"Crescimento terminal (g) acima do teto prudencial para {currency.upper()}.",
                observed=terminal_growth,
                threshold=g_cap,
                suggested_check="Confirmar se g não mistura inflação/crescimento real ou perda de margem.",
            )
        )

    # 3. Peso do Valor Terminal no EV
    if _is_finite(tv_share_of_ev):
        if tv_share_of_ev >= cfg.tv_share_error:
            alerts.append(
                ValuationAlert(
                    code="TV_SHARE_EXTREME",
                    severity="error",
                    message="Valor Terminal responde por parcela extrema do EV; tese pouco ancorada no curto/médio prazo.",
                    observed=tv_share_of_ev,
                    threshold=cfg.tv_share_error,
                    suggested_check="Revisar horizonte de projeção, ROIC de convergência e premissas de FCFF.",
                )
            )
        elif tv_share_of_ev >= cfg.tv_share_warn:
            alerts.append(
                ValuationAlert(
                    code="TV_SHARE_HIGH",
                    severity="warning",
                    message="Peso elevado do Valor Terminal no EV.",
                    observed=tv_share_of_ev,
                    threshold=cfg.tv_share_warn,
                    suggested_check="Destacar sensibilidade a g e WACC no bull/bear case.",
                )
            )

    # 4. Preço justo implícito
    if not _is_finite(fair_value_per_share) or fair_value_per_share <= cfg.min_implied_price:
        alerts.append(
            ValuationAlert(
                code="INVALID_FAIR_VALUE",
                severity="error",
                message="Valor justo por ação não finito ou menor/igual a zero.",
                observed=fair_value_per_share,
                threshold=cfg.min_implied_price,
                suggested_check="Verificar dívida líquida, caixa, número de ações e sinais de FCFF.",
            )
        )

    # 5. Divergência de múltiplos (EV/EBITDA implícito vs mediana de pares)
    rel_diff: float | None = None
    if _is_finite(implied_ev_ebitda) and _is_finite(peer_median_ev_ebitda) and peer_median_ev_ebitda > 0:
        rel_diff = abs(implied_ev_ebitda - peer_median_ev_ebitda) / peer_median_ev_ebitda
        direction = "acima" if implied_ev_ebitda > peer_median_ev_ebitda else "abaixo"

        if rel_diff >= cfg.implied_mult_error_ratio:
            alerts.append(
                ValuationAlert(
                    code="MULTIPLES_DIVERGENCE_EXTREME",
                    severity="error",
                    message=f"EV/EBITDA implícito do DCF está {rel_diff*100:.1f}% {direction} da mediana de pares.",
                    observed=implied_ev_ebitda,
                    threshold=peer_median_ev_ebitda,
                    suggested_check="Auditar IFRS 16/dívida líquida, exclusões de pares e premissas de margem.",
                )
            )
        elif rel_diff >= cfg.implied_mult_warn_ratio:
            alerts.append(
                ValuationAlert(
                    code="MULTIPLES_DIVERGENCE_HIGH",
                    severity="warning",
                    message=f"EV/EBITDA implícito do DCF diverge {rel_diff*100:.1f}% {direction} da mediana de pares.",
                    observed=implied_ev_ebitda,
                    threshold=peer_median_ev_ebitda,
                    suggested_check="Exigir justificativa explícita de ROIC, ciclo ou governança no memo.",
                )
            )

    errors = [a for a in alerts if a.severity == "error"]
    warnings = [a for a in alerts if a.severity == "warning"]

    return {
        "can_publish_memo": len(errors) == 0,
        "requires_explicit_caveats": len(alerts) > 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "implied_vs_peer_rel_diff": rel_diff,
        "alerts": [asdict(a) for a in alerts],
    }