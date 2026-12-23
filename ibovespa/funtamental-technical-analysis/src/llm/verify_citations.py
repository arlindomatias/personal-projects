from __future__ import annotations

import re
from schemas.filing_extraction import Citation, FilingExtractionPayload


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_citations(
    payload: FilingExtractionPayload,
    chunk_lookup: dict[tuple[str, int], str],
) -> dict:
    """
    chunk_lookup: mapeia (doc_id, page) -> texto concatenado daquela página/chunk.
    Retorna relatório de citações válidas, inválidas e itens não recorrentes aprovados.
    """
    verified_quotes: list[dict] = []
    rejected_quotes: list[dict] = []

    def check_citation(owner: str, cit: Citation) -> bool:
        haystack = chunk_lookup.get((cit.doc_id, cit.page))
        if not haystack:
            rejected_quotes.append({"owner": owner, "reason": "doc_or_page_not_found", "citation": cit.model_dump()})
            return False

        needle = _normalize_ws(cit.quote)
        hay_norm = _normalize_ws(haystack)
        if needle and needle in hay_norm:
            verified_quotes.append({"owner": owner, "doc_id": cit.doc_id, "page": cit.page})
            return True

        rejected_quotes.append({"owner": owner, "reason": "quote_not_found_in_source", "citation": cit.model_dump()})
        return False

    for m in payload.metrics:
        if m.value is not None:
            check_citation(f"metric:{m.name}", m.citation)

    trusted_one_offs = []
    for item in payload.non_recurring_items:
        ok = check_citation(f"one_off:{item.item_type}", item.citation)
        if ok and item.confidence >= 0.70:
            trusted_one_offs.append(item)

    return {
        "verified_count": len(verified_quotes),
        "rejected_count": len(rejected_quotes),
        "rejected_quotes": rejected_quotes,
        "trusted_one_offs": [i.model_dump() for i in trusted_one_offs],
    }