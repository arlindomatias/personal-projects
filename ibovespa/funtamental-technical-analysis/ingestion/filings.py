from __future__ import annotations

import io
import zipfile
from pathlib import Path
import pandas as pd
import requests

CVM_DFP_ZIP_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{year}.zip"

SEC_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"

DEFAULT_TAGS = {
    "Revenues": "DRE",
    "RevenueFromContractWithCustomerExcludingAssessedTax": "DRE",
    "OperatingIncomeLoss": "DRE",
    "NetIncomeLoss": "DRE",
    "CashAndCashEquivalentsAtCarryingValue": "BPA",
    "DebtCurrent": "BPP",
    "ShortTermBorrowings": "BPP",
    "CommercialPaper": "BPP",
    "LongTermDebtCurrent": "BPP",
    "LongTermDebtNoncurrent": "BPP",
    "LongTermDebt": "BPP",
    "MinorityInterest": "BPP",
    "DepreciationDepletionAndAmortization": "DFC",
    "DepreciationAmortizationAndAccretionNet": "DFC",
    "DepreciationAndAmortization": "DFC",
    "NetCashProvidedByUsedInOperatingActivities": "DFC",
    "PaymentsToAcquirePropertyPlantAndEquipment": "DFC",
}


def fetch_cvm_dfp_normalized(
    year: int,
    cvm_codes: list[int] | None = None,
    out_dir: Path = Path("data/processed"),
    out_path: Path | None = None,
    scope: str = "con",
) -> pd.DataFrame:
    """Baixa o ZIP anual da CVM (DFP) e normaliza DRE, BPA, BPP e DFC.

    scope: "con" (consolidado) ou "ind" (individual, para quem não publica consolidado).
    """
    url = CVM_DFP_ZIP_URL.format(year=year)
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()

    targets = {
        f"DRE_{scope}": "DRE",
        f"BPA_{scope}": "BPA",
        f"BPP_{scope}": "BPP",
        f"DFC_MI_{scope}": "DFC_MI",
    }
    frames: list[pd.DataFrame] = []

    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        for member in zf.namelist():
            matched_stmt = next((stmt for key, stmt in targets.items() if key in member), None)
            if not matched_stmt or not member.endswith(".csv"):
                continue

            raw = zf.read(member)
            df = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin1", dtype={"CD_CVM": str})
            df["CD_CVM_INT"] = pd.to_numeric(df["CD_CVM"], errors="coerce")

            if cvm_codes:
                df = df[df["CD_CVM_INT"].isin(cvm_codes)]

            if df.empty:
                continue

            # Mantém apenas o exercício mais recente (evita misturar comparativo 'PENÚLTIMO')
            if "ORDEM_EXERC" in df.columns:
                df = df[df["ORDEM_EXERC"].astype(str).str.upper() == "ÚLTIMO"]
                if df.empty:
                    continue

            # Uma empresa pode ter duas DFPs no mesmo ano (ex.: TEND3 em 2023, março e dezembro)
            df = df[df["DT_REFER"] == df.groupby("CD_CVM")["DT_REFER"].transform("max")]

            # Mantém apenas a última versão reapresentada do período
            if "VERSAO" in df.columns:
                df = df.sort_values("VERSAO", kind="stable").drop_duplicates(
                    subset=["CD_CVM", "DT_REFER", "CD_CONTA"], keep="last"
                )

            scale_mult = pd.to_numeric(
                df["ESCALA_MOEDA"].map({"MIL": 1_000.0, "UNIDADE": 1.0}),
                errors="coerce",
            ).fillna(1_000.0)
            value_abs = pd.to_numeric(df["VL_CONTA"], errors="coerce") * scale_mult

            raw_currency = df["MOEDA"].astype(str) if "MOEDA" in df.columns else pd.Series("BRL", index=df.index)
            currency = raw_currency.str.strip().str.upper().replace({"REAL": "BRL"})

            norm = pd.DataFrame({
                "source": "CVM_DFP",
                "entity_id": df["CD_CVM"].astype(str),
                "company_name": df["DENOM_CIA"],
                "statement": matched_stmt,
                "account_code": df["CD_CONTA"].astype(str),
                "account_name": df["DS_CONTA"].astype(str),
                "period_end": pd.to_datetime(df["DT_REFER"], errors="coerce").dt.strftime("%Y-%m-%d"),
                "form": "DFP",
                "value": value_abs,
                "currency": currency,
            })
            frames.append(norm)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)
    target_path = out_path if out_path is not None else (out_dir / f"cvm_dfp_{year}_normalized.parquet")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(target_path, index=False)
    return result


def fetch_sec_companyfacts_normalized(
    cik: int | str,
    user_agent: str,
    tags: dict[str, str] | None = None,
    out_dir: Path = Path("data/processed"),
) -> pd.DataFrame:
    """Baixa companyfacts XBRL da SEC EDGAR e normaliza tags selecionadas em USD."""
    cik10 = str(cik).zfill(10)
    url = SEC_FACTS_URL.format(cik10=cik10)
    headers = {"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}

    resp = requests.get(url, headers=headers, timeout=60)
    resp.raise_for_status()
    payload = resp.json()

    entity_name = payload.get("entityName", "")
    us_gaap = payload.get("facts", {}).get("us-gaap", {})
    tag_map = tags or DEFAULT_TAGS

    rows: list[dict] = []
    for tag, stmt in tag_map.items():
        concept = us_gaap.get(tag)
        if not concept:
            continue
        usd_items = concept.get("units", {}).get("USD", [])
        for item in usd_items:
            form = item.get("form")
            if form not in {"10-K", "10-Q", "20-F"}:
                continue
            rows.append({
                "source": "SEC_XBRL",
                "entity_id": cik10,
                "company_name": entity_name,
                "statement": stmt,
                "account_code": tag,
                "account_name": concept.get("label", tag),
                "period_start": item.get("start"),
                "period_end": item.get("end"),
                "filed": item.get("filed"),
                "form": form,
                "value": float(item["val"]),
                "currency": "USD",
            })

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df = df.sort_values("filed").drop_duplicates(
        subset=["account_code", "period_start", "period_end", "form"], keep="last"
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"sec_cik_{cik10}_normalized.parquet"
    df.to_parquet(out_path, index=False)
    return df
