from __future__ import annotations

import pandas as pd

from engine.adapter import lease_debt_accounts


def test_lease_debt_ignores_loans_provisions_and_disputes() -> None:
    accounts = pd.DataFrame([
        ("2.01.05.02.07", "Arrendamento Mercantil", 10.0),
        ("2.02.02.02.08", "Passivos de arrendamento", 90.0),
        ("2.02.01.03", "Financiamento por Arrendamento", 50.0),
        ("2.01.06.02.06", "Provisão para Multas de Contratos de Arrendamento", 5.0),
        ("2.02.02.02.09", "Arrendamentos e concessões em litígio e parcelados", 40.0),
        ("1.02.03.02", "Direito de Uso em Arrendamento", 70.0),
    ], columns=["account_code", "account_name", "value"])
    assert lease_debt_accounts(accounts)["value"].sum() == 100.0
