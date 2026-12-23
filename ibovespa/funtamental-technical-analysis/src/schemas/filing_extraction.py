from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator

ItemImpact = Literal["positive", "negative", "ambiguous"]
ItemType = Literal[
    "impairment",
    "gain_loss_disposal",
    "tax_credit_reversal",
    "litigation_provision",
    "restructuring",
    "fx_one_off",
    "ifrs16_lease_note",
    "other",
]


class Citation(BaseModel):
    doc_id: str = Field(..., min_length=1)
    page: int = Field(..., ge=1)
    section: str = Field(..., min_length=1)
    quote: str = Field(..., min_length=10, max_length=400)


class ExtractedMetric(BaseModel):
    name: str
    value: float | None = None
    unit: Literal["BRL", "BRL_thousand", "BRL_million", "pct", "unknown"] = "unknown"
    period_label: str
    is_explicit_in_text: bool = True
    citation: Citation


class NonRecurringItem(BaseModel):
    item_type: ItemType
    impact: ItemImpact
    description: str
    amount_stated: float | None = None
    unit: Literal["BRL", "BRL_thousand", "BRL_million", "unknown"] = "unknown"
    already_in_ebit_or_ebitda: Literal["yes", "no", "unclear"] = "unclear"
    confidence: float = Field(..., ge=0.0, le=1.0)
    citation: Citation


class FilingExtractionPayload(BaseModel):
    ticker: str
    doc_type: Literal["ITR", "DFP", "RELEASE", "TRANSCRIPT"]
    fiscal_period: str
    metrics: list[ExtractedMetric] = Field(default_factory=list)
    non_recurring_items: list[NonRecurringItem] = Field(default_factory=list)
    accounting_flags: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator("metrics")
    @classmethod
    def require_citations_for_values(cls, v: list[ExtractedMetric]) -> list[ExtractedMetric]:
        for m in v:
            if m.value is not None and not m.citation.quote.strip():
                raise ValueError(f"Métrica {m.name} com valor exige citação literal.")
        return v