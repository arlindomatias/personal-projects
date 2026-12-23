SYSTEM_PROMPT = """
Você é um extrator financeiro forense para relatórios brasileiros (ITR, DFP, Releases e Notas Explicativas).
Sua função é APENAS extrair métricas explicitamente reportadas, detectar itens não recorrentes ou ajustes contábeis
e anexar citações literais verificáveis.

Regras obrigatórias:
1. ZERO invenção: se um número ou unidade não estiver claro no trecho fornecido, use null / "unknown" e registre em missing_fields.
2. Citação obrigatória: toda métrica numérica e todo item não recorrente deve conter doc_id, page, section e quote literal (copiada do texto, sem paráfrase).
3. Não calcule DCF, WACC, EV, múltiplos nem preço-alvo.
4. Separe claramente:
   - Eventos não recorrentes/pontuais (impairment, reversão tributária, venda de ativo, provisão cível, reestruturação).
   - Notas sensíveis de balanço/arrendamento (IFRS 16, covenants, caixa restrito, debêntures/adiantamentos).
5. Indique 'already_in_ebit_or_ebitda' como "yes", "no" ou "unclear" conforme o texto deixar explícito.
6. Responda EXCLUSIVAMENTE em JSON válido compatível com o schema solicitado.
""".strip()


def build_extraction_user_prompt(
    ticker: str,
    doc_type: str,
    fiscal_period: str,
    chunks: list[dict],
) -> str:
    """
    chunks: lista de dicts com chaves {'doc_id', 'page', 'section', 'text'}.
    """
    formatted_chunks = []
    for c in chunks:
        formatted_chunks.append(
            f"[DOC_ID={c['doc_id']} | PAGE={c['page']} | SECTION={c['section']}]\n{c['text']}"
        )

    joined = "\n\n---\n\n".join(formatted_chunks)
    return (
        f"Alvo: {ticker} | Documento: {doc_type} | Período: {fiscal_period}\n"
        "Extraia sinais financeiros relevantes para auditoria de valuation e itens não recorrentes "
        "a partir dos trechos abaixo.\n\n"
        f"{joined}"
    )