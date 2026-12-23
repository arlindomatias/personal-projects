from __future__ import annotations

import json


def build_memo_prompt(
    ticker: str,
    dcf_out: dict,
    multiples_comp: dict,
    guardrails: dict,
    price_comparison: dict | None = None,
) -> str:
    payload = {
        "ticker": ticker,
        "dcf": dcf_out,
        "multiples_comparison": multiples_comp,
        "guardrails": guardrails,
    }
    if price_comparison is not None:
        payload["price_comparison"] = price_comparison
    return (
        "Você é um analista de equity. Redija um memo objetivo (tese, bull/bear case e riscos) "
        "usando EXCLUSIVAMENTE os números do JSON abaixo. Não recalcule valores nem ignore alertas.\n"
        "Se 'can_publish_memo' for false, interrompa a recomendação e liste apenas os bloqueios técnicos.\n"
        "Se 'requires_explicit_caveats' for true, inclua uma seção 'Limitações e Alertas' cobrindo cada alerta.\n\n"
        f"JSON:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )
