from __future__ import annotations

import pandas as pd

from scripts.new_config import build_config_template, detect_model_from_accounts


def test_detect_model_bank_vs_dcf() -> None:
    dre_bank = pd.DataFrame([{"CD_CONTA": "3.01", "DS_CONTA": "Receitas de Intermediação Financeira"}])
    dre_corp = pd.DataFrame([{"CD_CONTA": "3.01", "DS_CONTA": "Receita de Venda de Bens e/ou Serviços"}])
    bpp_bank = pd.DataFrame([{"CD_CONTA": "2.02.01", "DS_CONTA": "Depósitos"}])
    bpp_corp = pd.DataFrame([{"CD_CONTA": "2.02.01", "DS_CONTA": "Empréstimos e Financiamentos"}])

    assert detect_model_from_accounts(dre_bank, bpp_bank) == "bank"
    assert detect_model_from_accounts(dre_corp, bpp_bank) == "bank"
    assert detect_model_from_accounts(dre_corp, bpp_corp) == "dcf"


def test_build_config_template_computes_market_cap_and_padding() -> None:
    cfg_dcf = build_config_template(
        ticker="vale3",
        cvm_code="4170",
        year=2025,
        model="dcf",
        current_price=60.0,
        shares=4_500_000_000.0,
        net_income_ttm=30_000_000_000.0,
    )
    assert cfg_dcf["ticker"] == "VALE3"
    assert cfg_dcf["entity_id"] == "004170"
    assert cfg_dcf["model"] == "dcf"
    assert cfg_dcf["market"]["market_cap"] == 270_000_000_000.0
    assert cfg_dcf["output_dir"] == "outputs/VALE3"

    cfg_bank = build_config_template(
        ticker="itub4",
        cvm_code="019348",
        year=2025,
        model="bank",
    )
    assert cfg_bank["model"] == "bank"
    assert cfg_bank["primary_method"] == "justified_pb"
    assert "ke_grid" in cfg_bank["sensitivity"]
    assert "roe_grid" in cfg_bank["sensitivity"]
