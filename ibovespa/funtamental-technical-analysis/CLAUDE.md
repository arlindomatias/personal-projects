# Hybrid valuation pipeline for Ibovespa stocks

Status checked on 2026-12-23. See `README.md` for config fields and outputs.

## Core rule

- The LLM reads filings, structures data and cites quotes.
- Python does every calculation and check.
- Technical signals give timing context only. They never change fair value.

## Commands

```bash
conda activate ibovespa-valuation
python -m ingestion.prices
python run_valuation.py --config configs/wege3.json
python -m scripts.calibrate_assumptions --dry-run
python -m scripts.reverse_dcf
python -m pytest -q
```

Run everything from this folder. Paths are relative.

## Conventions

- Code messages, alerts and the README are in Portuguese.
- `configs/<ticker>.json` files are runnable. `configs/ibovespa/` holds only index composition.
- Prices live in `$DATA/b3_cotahist/`. `data/processed/` is the fallback.
- `data/` and `outputs/` are ignored by Git.
- Backtests need `available_date`, the filing delivery date. Never use `period_end`.
- `assumptions_reviewed: false` marks template assumptions. Set `true` only after review.

## Done

- **Ingestion:** CVM DFP, SEC companyfacts and B3 COTAHIST prices, saved as Parquet.
- **DCF:** FCFF, WACC, value neutral perpetuity, sensitivity grids and implied EV/EBITDA.
- **Banks and holdings:** justified P/B from ROE and Ke, plus two-stage DDM.
- **Guardrails:** WACC against g, terminal value share, invalid fair value, multiples.
- **LLM checks:** Pydantic schema, literal citation check and CVM reconciliation.
- **Technical snapshot:** trend, momentum, RSI, volatility, drawdown and split adjustment.
- **Backtest:** walk-forward engine with costs, volatility target and leakage tests.
- **Audit:** snapshot hash covers config, data and code.
- **Configs:** all 76 Ibovespa tickers have one. 63 use `dcf`, 11 `bank` and 2 `holding`.
- **Calibration:** sector growth, margin, capital turnover, beta and debt weight for 62 tickers.
- **WACC by term:** forward curve per year, lower perpetuity rate and spread per company.
- **Leases and goodwill:** leases count as debt. Goodwill is out of operating capital.
- **Reverse DCF:** margin, turnover and WACC implied by the price, for 63 tickers.
- **Affiliates:** equity income is out of EBIT. Stakes enter the equity bridge at book value.
- **Holdings:** CSAN3 and GOAU4 use a sum of parts. Listed stakes enter at market price.
- **Tests:** 76 pass.

All 76 configs run end to end with 2025 DFP data.

## Missing

### Next steps, in order

1. [x] Set cost of debt per company. Base the spread on interest coverage.
2. [x] Use a risk free rate by term, from the yield curve. Use a lower rate in perpetuity.
3. [x] Set growth rates by sector.
4. [x] Value CSAN3 and GOAU4 by their stakes in subsidiaries.
5. [ ] Calibrate the 11 `bank` configs. Start here:
   - Replace beta 1.0 with the `blume_beta` used for `dcf` configs.
   - Replace the flat 12.5% rate with the current curve.
   - Roll fair value to `price_date`, as the DCF does.
   - BBAS3 is reviewed and has no `price_date`. Ask before changing it.
   - BRAP4 and ITSA4 are holdings. Consider the `holding` model for them.
6. [ ] Review fragile inputs by hand:
   - PRIO3 target margin is 48.9%. The 2025 margin was 11.6%.
   - SUZB3 and EMBJ3 betas are 0.18 and 0.28.
   - AXIA3 and ISAE4 margins include regulatory effects.
   - EGIE3 stake sits at R$ 1.2 billion but earned R$ 0.7 billion in 2025. Book value is too low.
   - HAPV3 and RDOR3 cash may back insurance reserves.
   - BRAV3 fair value is R$ -58.79, the lowest of all. Check its inputs first.

Open Git items: branch `ibovespa-valuation-calibration` is pushed, without a pull request.
The deletions of `../fundamentus.bat` and `../ibovespa.bat` are not committed. Ask the user.

After each step, run the tests and all 76 configs. Compare fair values before and after.

### Valuation quality, first priority

- [ ] Review assumptions for 74 tickers. Only WEGE3 and BBAS3 are marked reviewed.
- [ ] Fix 28 DCF tickers with negative fair value. Guardrails block their memos.
- [ ] Fill `peers`. It is empty in every DCF config, so peer checks never run.
- [ ] Decide if unreviewed assumptions should block the memo. Today they only warn.

Negative fair value on 2026-12-23: ALOS3, ASAI3, AURE3, AXIA3, AZZA3, BRAV3, COGN3, CPLE3, CSMG3,
CSNA3, CYRE3, ENEV3, ENGI11, EQTL3, HAPV3, HYPE3, IGTI11, KLBN11, LREN3, MBRF3,
MGLU3, MOTV3, MRVE3, RAIL3, RENT3, SMFT3, USIM5, YDUQ3.

Known causes:

- Median DCF fair value sits 89% below price. No structural fix moved it out of the 83% to 96% range.
- The price implies a perpetuity WACC below the 11.4% risk free rate for 44 tickers.
- New investment in the 10 projected years still earns the historical ROIC.
- DCF equity rolls to `price_date` at the cost of equity. Dividends paid since are not deducted.
- WEGE3 has no `price_date`. The `bank` model does not roll at all.
- Terminal value share is 85% or more for 15 tickers.
- WEGE3 and the 11 `bank` configs still use the flat 12.5% rate.
- ROIC is below perpetuity WACC for 45 of 62 tickers. Growth then destroys value.

Holding rules, in `engine/holding.py`:

- Stakes and debt come from the 2026-09-30 ITR. Each number has document, page and quote.
- CSAN3 uses the corporate segment, not the parent company. Offshore debt sits outside the parent.
- Cosan Dez preferred shares and the Rumo swap count as debt.
- The 184.7 million Rumo shares in the swap count as owned.
- Moove and Radar enter at book value. Raízen enters at zero.
- Market prices only measure the holding discount. They say nothing about the subsidiaries.
- Holding running costs are not deducted.
- Update stakes and debt after each new ITR.

Calibration rules, in `scripts/calibrate_assumptions.py`:

- Margin and turnover use medians. Commodities and homebuilders take 8 years, others 3.
- Growth starts at the sector median of yearly revenue growth, over 8 years.
- In perpetuity, new investment earns the WACC. Terminal value is next year NOPAT over WACC.
- The projection has 10 years. Margin reaches its target in year 5.
- Growth then fades to terminal growth. Pooled years keep mergers from inflating it.
- Beta uses 104 weekly returns against BOVA11, with Blume adjustment.
- Debt weight is net debt over net debt, market cap and minorities.
- Rates come from Tesouro Direto, Focus and US Treasury, through `ingestion/yield_curve.py`.
- The perpetuity rate is the longest IPCA+ yield plus the longest Focus inflation.
- The spread uses the Damodaran table. Coverage is scaled by US over Brazil 10 year rates.
- Without scaling, 14% nominal rates push healthy companies to CCC.
- `references/goodwill.json` holds goodwill from filing notes, with page and quote.
- ENGI11 goodwill is not used. It sits inside concession rights.
- COGN3 impairment is taken fully from goodwill, as CPC 01 requires.
- The beta is already levered. Do not relever it.
- One week, ending 2026-10-30, has a large effect on betas. The market fell 18%.
- Add renamed tickers to `FORMER_TICKERS`, or their price history is cut.
- Configs with `assumptions_reviewed: true` are skipped.
- A company can file two DFPs in one year. TEND3 did in 2023. Keep only the latest.
- Never tune the rules to force positive values.

### LLM layer

- [ ] Call an LLM. The code only builds prompts and writes `memo_prompt.txt`.
- [ ] Parse and chunk filing PDFs, keeping page and section.
- [ ] Wire `llm/extract_prompt.py` into the pipeline. Nothing imports it.
- [ ] Use `trusted_one_offs` to normalize EBIT. They are reported but never applied.
- [ ] Record the prompt version in the snapshot.

### Data

- [ ] Ingest CVM ITR quarterly filings. Only the annual DFP is supported.
- [ ] Update `market` prices from COTAHIST. Configs hold fixed values.
- [ ] Adjust prices for cash dividends and small stock bonuses.

### Backtest and quant

- [ ] Configure a real backtest. No config has a `backtest` section.
- [ ] Build historical valuations with real delivery dates for `universe_records`.
- [ ] Handle survivorship bias. Configs cover only current index members.
- [ ] Test a LightGBM or XGBoost baseline with walk-forward validation.

### Operation

- [ ] Add a batch runner and a ranking table for all tickers.
- [ ] Add Monte Carlo and bull, base and bear scenarios to the DCF.

The LLM, Monte Carlo and ML items come from the original plan.
Read it with `git show d8ace31:./Planning.md`. The file was later removed.
