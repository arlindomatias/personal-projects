# Hybrid Valuation & Technical Analysis Pipeline

Pipeline híbrido e auditável de *valuation* de ações (CVM / SEC EDGAR) combinado com uma camada quantitativa de *backtest walk-forward* com custos de transação.

> **Princípio Central:** o **LLM** lê, estrutura e cita trechos; o **Python** calcula, valida e fecha o balanço; e os **modelos técnicos/quantitativos** atuam como camada de contexto, *timing* e controle de risco.

O planejamento completo está em [Planning.md](Planning.md) e a conversa de referência em [context.pdf](context.pdf).

## Estrutura do Projeto

```text
funtamental-technical-analysis/
├── configs/
│   ├── alvo3.json              # Exemplo sintético (ID fictício)
│   └── wege3.json              # Exemplo real com WEG (CD_CVM 005410, DFP 2025)
├── engine/
│   ├── adapter.py              # Parquet normalizado -> DcfInput e múltiplos de pares
│   ├── backtest.py             # Backtest walk-forward com custos e filtro temporal
│   ├── dcf.py                  # Motor DCF determinístico (FCFF, WACC, Gordon Growth)
│   ├── guardrails.py           # Travas de qualidade (WACC vs g, TV%, múltiplos)
│   └── sensitivity.py          # Matriz WACC x g e EV/EBITDA implícito
├── ingestion/
│   └── filings.py              # Ingestão CVM (DFP) e SEC EDGAR (XBRL) -> Parquet
├── llm/
│   ├── extract_prompt.py       # Prompt forense para extração de ITR/DFP
│   ├── verify_citations.py     # Validador determinístico de citações literais
│   └── memo.py                 # Prompt de relatório lendo apenas JSON validado
├── schemas/
│   └── filing_extraction.py    # Contratos Pydantic (citações e não recorrentes)
├── tests/
│   ├── test_backtest_no_leakage.py
│   └── test_reconcile_cvm.py
├── run_valuation.py            # Orquestrador ponta a ponta
├── environment.yml             # Especificação Conda (conda-forge)
├── environment.lock.yml        # Lockfile exato do ambiente Conda
├── Planning.md
└── context.pdf
```

## Ambiente (Conda)

Criar a partir do `environment.yml`:

```bash
conda env create -f environment.yml
conda activate ibovespa-valuation
```

Ou reproduzir as versões e *builds* exatos via lockfile:

```bash
conda env create -f environment.lock.yml
conda activate ibovespa-valuation
```

Dependências principais: Python 3.13, `pandas`, `numpy`, `pydantic>=2`, `pyarrow`, `requests`, `pytest`.

## Como Executar

Rode o orquestrador passando um arquivo JSON de configuração:

```bash
python run_valuation.py --config configs/wege3.json
```

> **Nota:** `configs/alvo3.json` usa um `CD_CVM` fictício (`019364`) apenas como referência de schema; para execução real contra a CVM, use `configs/wege3.json` (`005410`) ou outro `CD_CVM` válido em `dfp_cia_aberta_<ANO>.zip`.

### Configuração (`market`)

- `market_cap`: valor de mercado total (na moeda base ou ajustado por `fx_to_statement_ccy`).
- `shares`: número total de ações de referência.
- `current_price` *(opcional)*: preço mais recente por ação. Quando omitido, o pipeline deriva `market_cap / shares`.
- `ebitda_ttm` / `net_income_ttm` *(opcionais)*: valores TTM para múltiplos.
- `fx_to_statement_ccy` *(opcional, padrão `1.0`)*: fator de conversão cambial caso os dados de mercado estejam em outra moeda.

### Saída

O comando imprime um resumo JSON no terminal com moeda (`BRL`/`USD`), formatação com separador de milhar (`,`) e ponto decimal (`.`), e comparação entre valor justo estimado e preço mais recente (ex.: `R$ 13.69` vs. `R$ 47.00`, `-R$ 33.31`, `-70.87%`, status `subavaliada` / `sobreavaliada` / `em linha` com banda de ±5%).

Os artefatos completos são salvos em `outputs/<TICKER>/` (ignorado pelo Git):

- `valuation_snapshot.json` (`snapshot_hash`, `currency`, `audit`, `dcf`, `dcf_formatted`, `price_comparison`, `multiples_comparison`, `reconciliation`, `guardrails` e `backtest_metrics` quando configurado)
- `multiples.csv`
- `sensitivity_price.csv`, `sensitivity_tv_share.csv`, `sensitivity_implied_ev_ebitda.csv`
- `memo_prompt.txt`
- `backtest_equity_curve.csv` e `backtest_weights.csv` (quando `config["backtest"]` estiver presente)

Os arquivos Parquet baixados da CVM/SEC ficam em `data/processed/` (também ignorado pelo Git).

## Notas sobre Ingestão CVM

Em `ingestion/filings.py`:

- Normaliza `MOEDA` `"REAL"` → `"BRL"` (mantendo padrão ISO junto a `"USD"`).
- Filtra `ORDEM_EXERC == "ÚLTIMO"` para não misturar o comparativo `"PENÚLTIMO"` com o exercício atual.
- Ignora demonstrativos vazios após o filtro por `cvm_codes` e converte explicitamente `ESCALA_MOEDA` para float (compatível com `pandas 3`).

## Testes

```bash
pytest -v
```

Testes inclusos:

- `tests/test_backtest_no_leakage.py`: garante que o *backtest walk-forward* ignora snapshots de *valuation* com `available_date` posterior ao pregão.
- `tests/test_reconcile_cvm.py`: valida detecção de divergência de escala, inversão de sinal e tolerância numérica contra o Parquet normalizado da CVM.
