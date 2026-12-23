# Planejamento: Arquitetura Híbrida de Valuation e Análise Técnica para Ações

> **Princípio Central:** O **LLM** lê, estrutura e cita trechos; o **Python** calcula, valida e fecha o balanço; e os **modelos quantitativos/técnicos** atuam como camada de contexto, *timing* e controle de risco.

---

## 1. Fundamentos e Decisões de Arquitetura

### Por que não usar um LLM puro para *valuation*
* **Aritmética e consistência:** modelos de linguagem erram contas encadeadas (projeções, WACC, impostos, capital de giro, valor terminal) se não delegarem o cálculo a código ou planilha.
* **Dados vivos e defasagem:** *valuation* exige balanços recentes, dívida líquida, curva de juros e premissas auditáveis.
* **Risco de alucinação em premissas:** risco de inventar múltiplos de pares ou taxas de crescimento plausíveis no texto, mas incorretas na tese.

### Divisão de responsabilidades
| Camada | Tecnologia Principal | Papel |
| :--- | :--- | :--- |
| **Leitura e extração** | LLM (com *schema* rígido e citações) | Ler ITR/DFP, 10-K/10-Q e transcrições; extrair fatos e sinalizar ambiguidades. |
| **Cálculo e *valuation*** | Python (determinístico) | Executar DCF (FCFF/FCFE), WACC, valor terminal, múltiplos de pares e sensibilidade. |
| **Contexto e *timing*** | ML tabular / séries temporais | Filtrar tendência, volatilidade, *timing* de entrada e *position sizing*. |
| **Relatório e revisão** | LLM (somente leitura do output) | Redigir tese e *bull/bear case* sem recalcular números em texto. |

---

## 2. Arquitetura Híbrida de Valuation (5 Camadas)

1. **Ingestão de dados determinística:** coleta de demonstrativos (CVM/Rad, SEC EDGAR, provedores de mercado) e *quotes* (preço, *shares*, dívida líquida, caixa, curva de juros).
2. **Parsing & chunking de documentos:** PDFs de ITR/DFP, 10-K/10-Q e transcrições de *earnings*, preservando número de página, tabela e seção.
3. **Extração estruturada com LLM (*schema* rígido):** saída em JSON validado (Pydantic) com *citations* (trecho/página) e sinalização de itens não recorrentes, IFRS 16 e contingências.
4. **Motor de cálculo em Python:** DCF (FCFF/FCFE), WACC, valor terminal (Gordon e/ou múltiplos de saída), múltiplos de pares (EV/EBITDA, P/L, EV/EBIT), matriz de sensibilidade e *Monte Carlo*.
5. **Revisão e relatório:** o LLM redige a tese e os cenários (*bull/base/bear*) **somente** lendo o JSON de saída do Python.

### Estrutura de pastas sugerida
```text
valuation_hybrid/
├── data/
│   ├── raw/            # PDFs, XBRL/JSON da CVM/SEC, cotações
│   └── processed/      # tabelas normalizadas
├── schemas/
│   └── filings.py      # contratos Pydantic (extração + premissas)
├── llm/
│   ├── extract.py      # leitura de relatórios -> JSON citado
│   └── memo.py         # geração de relatório a partir do output do DCF
├── engine/
│   ├── dcf.py          # FCFF, WACC, valor presente, sensibilidade
│   └── multiples.py    # EV/EBITDA, P/L, comparáveis
├── quant/
│   ├── features.py     # indicadores estacionários e ranks cross-seccionais
│   └── backtest.py     # validação walk-forward com custos reais
├── tests/
│   └── test_math.py    # reconciliação de balanço e invariantes
└── run_valuation.py
```

---

## 3. Contratos de Dados e Travas de Qualidade

### Contratos Pydantic (fronteira anti-alucinação)
* **`Citation`:** `doc_id`, `page`, `quote` (rastreabilidade obrigatória).
* **`ExtractedSignals`:** `ticker`, `fiscal_period`, `revenue_ttm`, `ebit_ttm`, `capex_ttm`, `net_debt`, `cash_and_equiv`, `one_off_items_note`, `citations`.
* **`DcfAssumptions`:** `growth_rates`, `ebit_margin_target`, `tax_rate`, `sales_to_capital`, `risk_free_rate`, `equity_risk_premium`, `beta`, `cost_of_debt_pre_tax`, `debt_weight`, `terminal_growth`.

### Travas obrigatórias antes da geração do relatório
* **Consistência de WACC:** abortar cálculo se `WACC <= g`.
* **Auditoria de Valor Terminal:** alertar quando o Valor Terminal representar mais de 70%–80% do EV.
* **Reconciliação com múltiplos:** comparar o *implied multiple* do DCF (ex.: EV/EBITDA implícito no ano 1) contra a mediana/média aparada (*trimmed mean*) dos pares, aplicando *haircut* de liquidez ou governança quando cabível.
* **Verificação de unidades:** checar R$ vs. mil R$ vs. milhões e classes de ações (ON + PN quando aplicável).

### Controle de qualidade e custos
* **Dois passes de validação:** Passe 1 extrai números e citações; Passe 2 (ou verificação em código) cruza itens extraídos com a tabela oficial do demonstrativo.
* **Grade de sensibilidade:** gerar sempre matriz `WACC x g` (ou `Margem EBIT x Múltiplo de saída`) em vez de um preço-alvo único.
* **Versionamento:** salvar `input_snapshot_hash`, data-base dos preços e versão do *prompt* junto ao resultado.

---

## 4. Camada de Análise Técnica e Modelos Quantitativos

### Famílias de modelos recomendadas
| Família | Uso Recomendado | Pontos de Atenção |
| :--- | :--- | :--- |
| **Árvores e *boosting* tabular** (`LightGBM`, `XGBoost`, `CatBoost`) | *Baseline* principal com retornos multi-horizonte, volatilidade, *drawdown*, volume e *ranks* cross-seccionais. | Mais robusto em dados financeiros ruidosos. |
| **Séries temporais** (TCN, GRU/LSTM, PatchTST) | Capturar dependências temporais não lineares. | Em dados diários, costumam empatar ou perder para GBDT regularizado se o *dataset* for pequeno. |
| **Visão em gráficos** (CNNs, ViTs sobre *candlesticks*) | Pesquisa experimental de padrões visuais. | Alta sensibilidade a escala, *lookback* arbitrário e memorização de padrões espúrios. |
| **Aprendizado por reforço (RL)** | Execução, *position sizing* e *hedging*. | Função de recompensa difícil de calibrar em mercados não estacionários. |

### Armadilhas a evitar fora da amostra
* **Vazamento de dados (*leakage*):** nunca normalizar com estatísticas da janela inteira nem usar *splits* aleatórios; usar validação temporal (*walk-forward* / *purged CV*) e tratar viés de sobrevivência.
* **Não estacionariedade:** sinais de *momentum* ou reversão mudam de comportamento em choques de juros ou liquidez.
* **Custos e execução:** incluir taxas, emolumentos, *slippage*, aluguel de ações e impacto de mercado.
* **Overfitting por tentativa e erro:** controlar múltiplos testes de combinações de indicadores (RSI, MACD, bandas).

---

## 5. Integração e Governança de Risco

1. **Fundamento / *valuation* (Python + LLM):** define o universo elegível, a margem de segurança e a tese.
2. **Sinais técnicos / quantitativos (ML clássico):** auxiliam em *timing* de entrada/parcial, filtro de tendência/volatilidade e dimensionamento de posição por volatilidade.
3. **Risco e governança:** limites de *drawdown*, *turnover* máximo e validação com custos reais antes de qualquer alocação.

---

## 6. Roadmap de Implementação

- [ ] **Fase 1 — Base de dados e contratos:** criar schemas Pydantic (`filings.py`) e ingestão determinística de balanços/cotações.
- [ ] **Fase 2 — Motor de *valuation*:** implementar `dcf.py`, `multiples.py`, matriz de sensibilidade e testes unitários (`test_math.py`).
- [ ] **Fase 3 — Pipeline LLM:** construir `extract.py` (com citações e checagem de unidades) e `memo.py` (consumindo apenas o JSON final).
- [ ] **Fase 4 — Camada quantitativa:** criar `features.py` (estacionárias) e `backtest.py` (*walk-forward* + custos reais).
- [ ] **Fase 5 — Orquestração e versionamento:** integrar no `run_valuation.py` com registro de *hash*, data-base e versão de *prompt*.