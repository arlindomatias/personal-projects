#!/usr/bin/env python3
"""Magic Formula ranking of Brazilian stocks, using data from Fundamentus.

Based on "The Little Book That Beats the Market" by Joel Greenblatt.
The ranking is saved to fundamentus_YYYYMMDD_HHMMSS.xlsx in the current folder.
"""
import importlib
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from datetime import datetime


def ensure_package(import_name, pip_name=None):
    """Import a module; if it is not installed, install it with pip and import it again."""
    try:
        return importlib.import_module(import_name)
    except ImportError:
        pip_name = pip_name or import_name.split('.')[0]
        print(f"Installing {pip_name}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])
        importlib.invalidate_caches()
        return importlib.import_module(import_name)


pd = ensure_package('pandas')
BeautifulSoup = ensure_package('bs4', 'beautifulsoup4').BeautifulSoup
ensure_package('openpyxl')  # used by pandas to write the Excel file

### Build the table of indicators from Fundamentus

RESULTS_URL = 'https://fundamentus.com.br/resultado.php'

# Fundamentus column headers (in Portuguese) and their English names.
# Columns marked (%) hold percentages: 6.5 means 6.5%.
COLUMN_NAMES = {
    'Papel': 'Ticker',
    'Cotação': 'Price',
    'P/L': 'P/E',
    'P/VP': 'P/B',
    'PSR': 'P/Sales',
    'Div.Yield': 'Dividend yield (%)',
    'P/Ativo': 'P/Assets',
    'P/Cap.Giro': 'P/Working capital',
    'P/EBIT': 'P/EBIT',
    'P/Ativ Circ.Liq': 'P/Net current assets',
    'EV/EBIT': 'EV/EBIT',
    'EV/EBITDA': 'EV/EBITDA',
    'Mrg Bruta': 'Gross margin (%)',
    'Mrg Ebit': 'EBIT margin (%)',
    'Mrg. Líq.': 'Net margin (%)',
    'Liq. Corr.': 'Current ratio',
    'ROIC': 'ROIC (%)',
    'ROE': 'ROE (%)',
    'Liq.2meses': 'Avg daily volume, 2 months (R$)',
    'Patrim. Líq': 'Equity (R$)',
    'Dív.Líq/ Patrim.': 'Net debt/Equity',
    'Cresc. Rec.5a': 'Revenue growth, 5 years (%)',
}


def download_table(url, attempts=5):
    """Download the 'resultado' table from Fundamentus.

    The site sometimes returns an empty page; when that happens, wait and try again.
    """
    for attempt in range(attempts):
        html = urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'})).read()
        table = BeautifulSoup(html, 'html.parser').find('table', {'id': 'resultado'})
        if table is not None:
            return table
        time.sleep(3)
    sys.exit(f"Fundamentus did not return the table from {url} after {attempts} attempts. Try again later.")


# Extract the main table
table = download_table(RESULTS_URL)
rows = table.find('tbody').find_all('tr')
column_names = [th.get_text(strip=True) for th in table.find('thead').find_all('th')]

# Collect the raw data
all_stocks = []
for row in rows:
    cells = row.find_all('td')
    all_stocks.append([c.get_text(strip=True) for c in cells])

df = pd.DataFrame(all_stocks, columns=column_names)


# Convert Brazilian-formatted strings ("1.234,56" or "6,5%") to floats
def to_float(x):
    if isinstance(x, str):
        x = x.replace('.', '').replace(',', '.').replace('%', '')
        try:
            return float(x)
        except ValueError:
            return x
    return x


for col in df.columns[1:]:
    df[col] = df[col].apply(to_float)

# Use English column names
df = df.rename(columns=COLUMN_NAMES)

### Magic Formula ("The Little Book That Beats the Market", Joel Greenblatt)

# Minimum liquidity: average daily traded volume over the last 2 months, in R$
MIN_LIQUIDITY = 1_000_000

# Sectors the book excludes: financials (EV and EBIT are not meaningful for them)
# and utilities (regulated prices). The keys are Fundamentus sector codes.
EXCLUDED_SECTORS = {
    2: 'Water and Sanitation',
    14: 'Electric Power',
    17: 'Gas',
    20: 'Financial Intermediaries',
    31: 'Pension Funds and Insurance',
    35: 'Receivables Securitization',
    37: 'Other Financial Services',
}

excluded_tickers = set()
for code, name in EXCLUDED_SECTORS.items():
    sector_table = download_table(f'{RESULTS_URL}?setor={code}')
    sector_tickers = [tr.find('td').get_text(strip=True) for tr in sector_table.find('tbody').find_all('tr')]
    print(f"Excluding {len(sector_tickers)} stocks from sector {name}")
    excluded_tickers.update(sector_tickers)
    time.sleep(1)  # short pause so we don't overload the site

# Filters: outside the excluded sectors, positive EBIT (EV/EBIT > 0) and enough liquidity
df = df[
    ~df['Ticker'].isin(excluded_tickers)
    & (df['EV/EBIT'] > 0)
    & (df['Avg daily volume, 2 months (R$)'] >= MIN_LIQUIDITY)
].copy()

# Ranking columns
# Price: the lower the EV/EBIT, the cheaper (same as the highest EBIT/EV in the book)
df['EV/EBIT rank'] = df['EV/EBIT'].rank(method='min', ascending=True).astype(int)
# Quality: the higher the ROIC, the more profitable
df['ROIC rank'] = df['ROIC (%)'].rank(method='min', ascending=False).astype(int)
df['Combined rank'] = df['EV/EBIT rank'] + df['ROIC rank']
df = df.sort_values('Combined rank')

# Use the ticker as the index
df = df.set_index('Ticker')

# Export to Excel
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
out_xlsx = f"fundamentus_{timestamp}.xlsx"
df.to_excel(out_xlsx)
print(f"Excel file saved to {out_xlsx}")
