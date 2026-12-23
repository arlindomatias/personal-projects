# Hybrid Valuation & Technical Analysis Pipeline

Pipeline híbrido e auditável de *valuation* de ações (CVM / SEC EDGAR) combinado com uma camada quantitativa de *backtest walk-forward* com custos de transação.

> **Princípio Central:** o **LLM** lê, estrutura e cita trechos; o **Python** calcula, valida e fecha o balanço; e os **modelos técnicos/quantitativos** atuam como camada de contexto, *timing* e controle de risco.

O planejamento completo está em [Planning.md](Planning.md) e a conversa de referência em [context.pdf](context.pdf).

## Estrutura do Projeto

```text
funtamental-technical-analysis/
├── configs/
│   ├── bbas3.json              # Exemplo real bancário (BB, CD_CVM 001023, DFP 2025)
│   ├── ibovespa.json           # Composição oficial do Ibovespa (B3)
│   └── wege3.json              # Exemplo real DCF (WEG, CD_CVM 005410, DFP 2025)
├── engine/
│   ├── adapter.py              # Parquet normalizado -> DcfInput e múltiplos de pares
│   ├── backtest.py             # Backtest walk-forward com custos e filtro temporal
│   ├── bank_valuation.py       # Valuation bancário (P/VP justo ROE/Ke + DDM 2 estágios)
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
├── scripts/
│   └── new_config.py           # Helper para buscar CD_CVM e gerar configs/<ticker>.json
├── tests/
│   ├── test_backtest_no_leakage.py
│   ├── test_bank_valuation.py
│   ├── test_new_config.py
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
# Empresa não financeira (model: "dcf")
python run_valuation.py --config configs/wege3.json

# Banco (model: "bank": P/VP justo via ROE/Ke + DDM em 2 estágios)
python run_valuation.py --config configs/bbas3.json
```

### Adicionar novos papéis

Use o helper `scripts/new_config.py` para buscar o `CD_CVM` na CVM, detectar automaticamente se o papel é `bank` ou `dcf`, preencher o lucro líquido base e gerar `configs/<ticker>.json`:

```bash
# Listar empresas correspondentes
python scripts/new_config.py --ticker ITUB4 --search ITAU --list-only

# Gerar template pronto para VALE3
python scripts/new_config.py --ticker VALE3 --cvm-code 004170 --current-price 60.0 --shares 4500000000
```

> **Nota:** `configs/ibovespa.json` lista os ativos oficiais da carteira teórica do Ibovespa (ticker, nome, tipo, peso e quantidade teórica obtidos da B3). Para execução real contra a CVM, use `configs/wege3.json`, `configs/bbas3.json` ou gere um novo config com `scripts/new_config.py`. O cache Parquet fica separado por empresa (`data/processed/cvm_dfp_<ANO>_<CD_CVM>_normalized.parquet`).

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
- `tests/test_bank_valuation.py`: valida P/VP justo, DDM, bloqueio `Ke <= g`, sensibilidade `Ke x ROE` e guardrails bancários.
- `tests/test_new_config.py`: valida detecção automática `bank` vs. `dcf` e geração do template JSON.
- `tests/test_reconcile_cvm.py`: valida detecção de divergência de escala, inversão de sinal e tolerância numérica contra o Parquet normalizado da CVM.
