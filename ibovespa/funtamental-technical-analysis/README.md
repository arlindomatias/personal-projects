# Hybrid Valuation & Technical Analysis Pipeline

Pipeline híbrido e auditável de *valuation* de ações (CVM / SEC EDGAR) combinado com uma camada quantitativa de *backtest walk-forward* com custos de transação.

> **Princípio Central:** o **LLM** lê, estrutura e cita trechos; o **Python** calcula, valida e fecha o balanço; e os **modelos técnicos/quantitativos** atuam como camada de contexto, *timing* e controle de risco.

## Estrutura do Projeto

```text
funtamental-technical-analysis/
├── configs/
│   ├── bbas3.json              # Exemplo real bancário (BB, CD_CVM 001023, DFP 2025)
│   ├── <ticker>.json           # Um config executável por ativo do Ibovespa
│   ├── ibovespa/               # Composição oficial do Ibovespa (B3), um JSON por ticker
│   └── wege3.json              # Exemplo real DCF (WEG, CD_CVM 005410, DFP 2025)
├── engine/
│   ├── adapter.py              # Parquet normalizado -> DcfInput e múltiplos de pares
│   ├── backtest.py             # Backtest walk-forward com custos e filtro temporal
│   ├── bank_valuation.py       # Valuation bancário (P/VP justo ROE/Ke + DDM 2 estágios)
│   ├── holding.py              # Soma das partes de holdings
│   ├── dcf.py                  # Motor DCF determinístico (FCFF, WACC, valor terminal)
│   ├── reconcile.py            # Reconciliação da extração do LLM contra a CVM
│   ├── technical.py            # Leitura técnica do último pregão (tendência, RSI, volatilidade)
│   ├── reverse_dcf.py          # Margem, giro e WACC implícitos no preço
│   ├── guardrails.py           # Travas de qualidade (WACC vs g, TV%, múltiplos)
│   └── sensitivity.py          # Matriz WACC x g e EV/EBITDA implícito
├── ingestion/
│   ├── filings.py              # Ingestão CVM (DFP) e SEC EDGAR (XBRL) -> Parquet
│   ├── prices.py               # Preços históricos da B3 (COTAHIST) -> Parquet
│   └── yield_curve.py          # Juros por prazo (Tesouro Direto, Focus e Treasury)
├── llm/
│   ├── extract_prompt.py       # Prompt forense para extração de ITR/DFP
│   ├── verify_citations.py     # Validador determinístico de citações literais
│   └── memo.py                 # Prompt de relatório lendo apenas JSON validado
├── schemas/
│   └── filing_extraction.py    # Contratos Pydantic (citações e não recorrentes)
├── references/
│   └── goodwill.json           # Ágio lido nas notas explicativas, com citações
├── scripts/
│   ├── calibrate_assumptions.py  # Crescimento, margem, giro, beta, dívida, spread e juros
│   ├── new_config.py           # Helper para buscar CD_CVM e gerar configs/<ticker>.json
│   └── reverse_dcf.py          # Tabela do DCF reverso
├── tests/
│   ├── test_backtest_no_leakage.py
│   ├── test_bank_valuation.py
│   ├── test_calibrate_assumptions.py
│   ├── test_configs.py
│   ├── test_equity_investments.py
│   ├── test_holding.py
│   ├── test_lease_debt.py
│   ├── test_new_config.py
│   ├── test_pipeline_integrity.py
│   ├── test_reconcile_cvm.py
│   ├── test_reverse_dcf.py
│   ├── test_sec_ingestion.py
│   ├── test_technical.py
│   └── test_yield_curve.py
├── run_valuation.py            # Orquestrador ponta a ponta
├── environment.yml             # Especificação Conda (conda-forge)
└── environment.lock.yml        # Lockfile exato do ambiente Conda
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

# Holding (model: "holding": soma das partes)
python run_valuation.py --config configs/csan3.json
```

### Análise técnica

Baixe os preços antes de rodar o valuation. São cerca de 200 MB para dois anos:

```bash
python -m ingestion.prices                    # ano anterior e atual
python -m ingestion.prices --years 2024 2025  # anos específicos
```

Os arquivos vão para `$DATA/b3_cotahist/`. Se `$DATA` não estiver definida, vão para `data/processed/`. Se o disco de `$DATA` estiver desconectado, o download para com erro e a leitura usa `data/processed/`.

O ano atual é baixado de novo a cada execução. Com os preços salvos, `run_valuation.py` preenche a seção `technical` do snapshot e do memo:

- **Tendência:** `alta` se preço > média de 50 > média de 200 pregões. `baixa` na ordem inversa. Nos demais casos, `indefinida`.
- **Demais indicadores:** momentum de 21, 63 e 252 pregões, RSI de 14, volatilidade, drawdown de 252 pregões e volume.

A seção é contexto de timing e não altera o valor justo. Os preços são ajustados por desdobramentos e grupamentos, com o fator inferido da marcação ex da B3 e do salto de preço. Bonificações pequenas e proventos em dinheiro não são ajustados. Saltos de 5% ou mais nessas datas aparecem em `events_252d`.

### Adicionar novos papéis

Use o helper `scripts/new_config.py` para buscar o `CD_CVM` na CVM, detectar automaticamente se o papel é `bank` ou `dcf`, preencher o lucro líquido base e gerar `configs/<ticker>.json`:

```bash
# Listar empresas correspondentes
python scripts/new_config.py --ticker ITUB4 --search ITAU --list-only

# Gerar template pronto para VALE3
python scripts/new_config.py --ticker VALE3 --cvm-code 004170 --current-price 60.0 --shares 4500000000
```

> **Nota:** `configs/ibovespa/<ticker>.json` traz cada ativo da carteira teórica do Ibovespa (ticker, nome, tipo, peso e quantidade teórica obtidos da B3). Esses arquivos não são configs do pipeline. Os configs executáveis ficam em `configs/<ticker>.json`. Para outros papéis, use `scripts/new_config.py`. O cache Parquet fica separado por empresa (`data/processed/cvm_dfp_<ANO>_<CD_CVM>_normalized.parquet`).

### Calibrar premissas do DCF

```bash
python -m scripts.calibrate_assumptions --dry-run  # só mostra
python -m scripts.calibrate_assumptions            # grava nos configs
```

Atualiza os configs DCF com `assumptions_reviewed: false`. Exige os preços da B3 já baixados.

- **`growth_rates`:** o ano 1 usa a mediana dos crescimentos anuais da receita do setor em 8 anos, e a taxa converge linearmente até `terminal_growth` no ano 10. A margem EBIT chega ao alvo no ano 5. Os setores ficam em `SECTORS`, no script. Papel novo com `dcf` precisa entrar nessa lista.
- **`beta`:** 104 retornos semanais contra BOVA11, com ajuste de Blume.
- **`debt_weight`:** dívida líquida / (dívida líquida + valor de mercado + minoritários). Inclui arrendamentos.
- **`risk_free_curve`:** taxa a termo de cada ano projetado, pelo Tesouro Prefixado do último dia disponível. Além do prazo mais longo dele, usa o Prefixado com juros semestrais.
- **`risk_free_terminal`:** juro da perpetuidade. Compõe o Tesouro IPCA+ mais longo com o IPCA do ano mais distante no Focus.
- **`credit_spread`:** rating sintético de Damodaran pela cobertura de juros, EBIT / despesa financeira, mediana de 3 anos. A cobertura é dividida pela razão entre os juros de 10 anos dos EUA e do Brasil, porque a tabela supõe juros americanos.
- **`wacc_grid`:** recentrada no WACC da perpetuidade, em passos de 1 p.p. Cada linha desloca também o WACC dos anos projetados.
- **`ebit_margin_target` e `sales_to_capital`:** mediana da margem EBIT e de receita / capital operacional: 8 anos para commodities e construtoras, 3 para os demais. O capital operacional inclui arrendamentos e exclui caixa, aplicações, participações e ágio. O ágio vem das contas da CVM ou, quando ela não o separa, de `references/goodwill.json`, com página e citação das notas explicativas. Se o capital sem ágio não for positivo em nenhum ano, o giro usa o capital com ágio.

O custo da dívida de cada ano é o juro do ano mais o `credit_spread`. Sem `risk_free_curve`, o DCF usa `risk_free_rate` e `cost_of_debt_pre_tax` fixos.

### Coligadas

O resultado de equivalência patrimonial (`3.04.06`) sai do EBIT, da margem e da cobertura de juros. As participações entram na ponte até o patrimônio pelo valor contábil: `1.02.02` menos `1.02.02.02`. Os valores aparecem em `audit.investments` e `audit.equity_income_excluded`.

### Holdings (`model: "holding"`)

CSAN3 e GOAU4 usam a soma das partes. O valor justo é a soma das participações listadas, a preço da B3 em `price_date`, com os demais ativos e passivos da holding pelo valor contábil.

- `holding.listed`: `ticker` e `shares` de cada participação listada, com as fontes.
- `holding.book_items`: caixa, participações não listadas e dívidas. Passivos têm sinal negativo.
- Cada número traz `doc`, `page` e `quote`. Os links ficam em `holding.documents`. `page` é a página do PDF.

O resultado mede o desconto da holding, não se as controladas estão caras ou baratas. O alerta `HOLDING_AT_MARKET_PRICES` leva esse aviso ao memo. O custo de manter a holding não é descontado. Atualize os dados a cada novo ITR.

### Valor terminal

Na perpetuidade, o investimento novo rende o WACC. O valor terminal é o NOPAT do ano seguinte dividido pelo WACC. O crescimento terminal só afeta esse NOPAT e a convergência do crescimento projetado, então a matriz WACC x g varia pouco em g.

### DCF reverso

```bash
python -m scripts.reverse_dcf   # depois de rodar run_valuation.py em todos os configs dcf
```

Calcula a margem EBIT, o giro e o WACC que igualam o valor justo ao preço. Resolve um fator por vez, com os demais fixos. Grava `outputs/reverse_dcf.csv` e compara a margem exigida com a melhor margem anual da empresa em 8 anos. Campo vazio indica que nenhum valor daquele fator alcança o preço.

### Configuração (`market`)

- `market_cap`: valor de mercado total (na moeda base ou ajustado por `fx_to_statement_ccy`).
- `shares`: número total de ações de referência.
- `current_price` *(opcional)*: preço mais recente por ação. Quando omitido, o pipeline deriva `market_cap / shares`.
- `price_date` *(opcional)*: data de `current_price`. O DCF leva o patrimônio da data do balanço até ela, pelo custo de capital próprio. Dividendos pagos nesse intervalo não são descontados. Vale só para `dcf`.
- `ebitda_ttm` / `net_income_ttm` *(opcionais)*: valores TTM para múltiplos.
  Use o lucro atribuído ao controlador (conta `3.11.01`).
- `fx_to_statement_ccy` *(opcional, padrão `1.0`)*: fator de conversão cambial caso os dados de mercado estejam em outra moeda.

A dívida do DCF soma os passivos de arrendamento publicados fora das contas de empréstimos. O valor aparece em `audit.lease_debt_outside_loans`.

### Outras opções do config

- `assumptions_reviewed` *(opcional, padrão `true`)*: `false` indica premissas de template e gera o alerta `ASSUMPTIONS_NOT_REVIEWED`.
- `statement_scope` *(opcional, padrão `con`)*: `ind` usa a DFP individual, para holdings e empresas sem consolidado.
- `aliases` *(opcional)*: códigos de conta próprios da empresa. Os códigos em `da` são somados. `short_term_debt` e `long_term_debt` também valem na calibração. No modelo `bank`, `minority_interest` é deduzido de `book_equity`.
- Para units, `shares` é o total em units equivalentes.

### Backtest (`backtest`, opcional)

- `ohlcv_path`: Parquet com `date`, `ticker`, `close` e `volume`. Se `close` for ajustado por proventos, inclua `close_raw` com o preço sem ajuste.
- `available_date` *(obrigatório)*: data de entrega do DFP/10-K. Não use `period_end`.
- `universe_records` *(opcional)*: outros ativos ou revisões históricas do valor justo. Exige `ticker`, `available_date`, `eligible` e `fair_value_per_share`.
- `params` *(opcional)*: campos de `BacktestConfig`.

O ativo só entra se passar nos guardrails e tiver upside acima de `min_upside` (padrão 5%) sobre o fechamento do pregão anterior ao rebalanceamento.

### Saída

O comando imprime um resumo JSON no terminal com moeda (`BRL`/`USD`), formatação com separador de milhar (`,`) e ponto decimal (`.`), e comparação entre valor justo estimado e preço mais recente (ex.: `R$ 13.69` vs. `R$ 47.00`, `-R$ 33.31`, `-70.87%`, status `subavaliada` / `sobreavaliada` / `em linha` com banda de ±5%).

Os artefatos completos são salvos em `outputs/<TICKER>/` (ignorado pelo Git):

- `valuation_snapshot.json` (`snapshot_hash` de config + dados + código, `data_sha256`, `code_sha256`, `currency`, `audit`, `dcf_input`, `dcf`, `dcf_formatted`, `holding_valuation`, `price_comparison`, `technical`, `multiples_comparison`, `reconciliation`, `guardrails` e `backtest_metrics` quando configurado)
- `multiples.csv`
- `sensitivity_price.csv`, `sensitivity_tv_share.csv`, `sensitivity_implied_ev_ebitda.csv`
- `memo_prompt.txt`
- `backtest_equity_curve.csv` e `backtest_weights.csv` (quando `config["backtest"]` estiver presente)

Os arquivos Parquet baixados da CVM/SEC ficam em `data/processed/` (também ignorado pelo Git).

## Notas sobre Ingestão CVM

Em `ingestion/filings.py`:

- Normaliza `MOEDA` `"REAL"` → `"BRL"` (mantendo padrão ISO junto a `"USD"`).
- Filtra `ORDEM_EXERC == "ÚLTIMO"` para não misturar o comparativo `"PENÚLTIMO"` com o exercício atual.
- Se a empresa entregou duas DFPs no mesmo ano, usa só a de data mais recente.
- Ignora demonstrativos vazios após o filtro por `cvm_codes` e converte explicitamente `ESCALA_MOEDA` para float (compatível com `pandas 3`).

## Notas sobre Ingestão SEC

- TTM = último 10-K + acumulado do 10-Q atual - mesmo acumulado do ano anterior.
- Dívida e minoritários usam só tags presentes na data do último balanço.

## Testes

```bash
pytest -v
```

Testes inclusos:

- `tests/test_backtest_no_leakage.py`: garante que o *backtest walk-forward* ignora snapshots de *valuation* com `available_date` posterior ao pregão.
- `tests/test_bank_valuation.py`: valida P/VP justo, DDM, bloqueio `Ke <= g`, sensibilidade `Ke x ROE` e guardrails bancários.
- `tests/test_calibrate_assumptions.py`: valida crescimento por setor, margem, giro, beta, peso da dívida, spread de crédito e grade de WACC.
- `tests/test_configs.py`: valida os configs do Ibovespa e as opções `aliases`, `statement_scope` e `assumptions_reviewed`.
- `tests/test_equity_investments.py`: valida a saída das coligadas do EBIT e a entrada na ponte.
- `tests/test_holding.py`: valida a soma das partes, o preço na data exata, os guardrails e as fontes dos configs.
- `tests/test_lease_debt.py`: valida quais passivos de arrendamento entram na dívida.
- `tests/test_new_config.py`: valida detecção automática `bank` vs. `dcf` e geração do template JSON.
- `tests/test_pipeline_integrity.py`: valida data de divulgação obrigatória, filtro por desconto, bloqueio por citação rejeitada e dedução de minoritários.
- `tests/test_yield_curve.py`: valida taxas a termo, juro da perpetuidade, desconto por ano, valor terminal e correção até a data do preço.
- `tests/test_technical.py`: valida leitura do COTAHIST, ajuste de desdobramentos e indicadores.
- `tests/test_reverse_dcf.py`: valida que cada solução recupera a premissa por trás do preço.
- `tests/test_sec_ingestion.py`: valida TTM, dívida, D&A e minoritários da SEC.
- `tests/test_reconcile_cvm.py`: valida detecção de divergência de escala, inversão de sinal e tolerância numérica contra o Parquet normalizado da CVM.
