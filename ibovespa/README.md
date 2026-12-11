# ibovespa

Two Python scripts for following the Brazilian stock market.

## fundamentus.py: Magic Formula ranking

Downloads the indicators of every stock listed on [Fundamentus](https://fundamentus.com.br) and builds a
ranking inspired by the Magic Formula from *The Little Book That Beats the Market*, by Joel Greenblatt:

- **Price:** ranks by EV/EBIT (lower is better).
- **Quality:** ranks by ROIC (higher is better).
- **Combined rank:** the sum of the two ranks.

Left out of the ranking:

- companies with negative EBIT;
- stocks with average daily volume below R$ 1 million (`MIN_LIQUIDITY`);
- banks, insurers and other financials, plus electric power, gas and water utilities
  (sectors listed in `EXCLUDED_SECTORS`).

The result is saved to `fundamentus_YYYYMMDD_HHMMSS.xlsx`, in the folder you run the script from.

## ibovespa.py: interactive quotes dashboard

A [Shiny for Python](https://shiny.posit.co/py/) dashboard that opens in your browser:

- the Ibovespa index or any B3 stock (type the ticker, such as `PETR4`, and press Enter);
- line chart of the close or candlestick chart;
- two moving averages with an adjustable number of days;
- period selection, with shortcuts for 1 year, 5 years and the full history (since 2000);
- optional log scale.

Data comes from the Yahoo Finance chart API. Prices are adjusted for splits, but not for dividends.

## How to use

You need Python 3. Any missing packages are installed automatically the first time you run a script.

On Windows, double-click `fundamentus.bat` or `ibovespa.bat`. Or, in a terminal:

```
py fundamentus.py
py ibovespa.py
```

Keep the terminal window open while you use the dashboard; close it to stop the dashboard.

## Disclaimer

These scripts are a study tool and are not investment advice.
