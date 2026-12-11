#!/usr/bin/env python3
"""Interactive quotes dashboard (Ibovespa or a B3 stock), built with Shiny.

To open: py ibovespa.py  (the dashboard opens in your browser)
To close: close the terminal window or press Ctrl+C in it.
"""
import importlib
import subprocess
import sys
import json
import time
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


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
go = ensure_package('plotly.graph_objects', 'plotly')
ensure_package('shiny')
from plotly.offline import get_plotlyjs  # noqa: E402

from shiny import App, reactive, render, req, ui  # noqa: E402

DATA_START = date(2000, 1, 1)
TODAY = date.today()


def yahoo_symbol(text):
    """Turn what the user typed into the symbol Yahoo Finance uses.

    IBOV (or empty) becomes ^BVSP; a B3 stock such as PETR4 becomes PETR4.SA;
    symbols that already have a dot or start with ^ (e.g. AAPL.MX, ^GSPC) are kept as they are.
    """
    text = (text or '').strip().upper()
    if text in ('', 'IBOV', 'IBOVESPA', 'BVSP'):
        return '^BVSP'
    if '.' in text or text.startswith('^'):
        return text
    return f'{text}.SA'


def download_quotes(symbol, attempts=3):
    """Download daily open, high, low and close straight from the Yahoo Finance chart API.

    Returns a dict: with 'table', 'name' and 'is_index' on success, or with 'error'
    ('not_found' or 'network') on failure. Yahoo sometimes fails, so it retries.
    """
    start = int(datetime(DATA_START.year, DATA_START.month, DATA_START.day, tzinfo=timezone.utc).timestamp())
    url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}'
           f'?period1={start}&period2=9999999999&interval=1d')
    for _ in range(attempts):
        try:
            response = json.load(urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
            result = response['chart']['result'][0]
            meta = result.get('meta', {})
            if not result.get('timestamp'):
                return {'error': 'not_found'}
            dates = (pd.to_datetime(result['timestamp'], unit='s', utc=True)
                     .tz_convert('America/Sao_Paulo').tz_localize(None).normalize())
            quote_data = result['indicators']['quote'][0]
            table = pd.DataFrame({
                'Open': quote_data['open'],
                'High': quote_data['high'],
                'Low': quote_data['low'],
                'Close': quote_data['close'],
            }, index=dates, dtype=float).dropna(subset=['Close'])
            if not table.empty:
                return {
                    'table': table[~table.index.duplicated(keep='last')],
                    'name': meta.get('longName') or meta.get('shortName') or symbol,
                    'is_index': meta.get('instrumentType') == 'INDEX',
                }
        except HTTPError as error:
            if error.code == 404:  # Yahoo doesn't know this symbol: no point in retrying
                return {'error': 'not_found'}
            print(f"Failed to download {symbol}: {error}")
        except Exception as error:
            print(f"Failed to download {symbol}: {error}")
        time.sleep(3)
    return {'error': 'network'}


def format_number(value, decimals=0):
    """Format a number with thousands separators: 123,456 or 1,234.56"""
    return f"{value:,.{decimals}f}"


app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.input_text('asset', 'Asset', value='IBOV', placeholder='IBOV, PETR4, VALE3...', update_on='blur'),
        ui.p('Type the ticker and press Enter. IBOV is the Ibovespa index.', class_='text-muted small mt-n2'),
        ui.input_date_range(
            'period', 'Period',
            start=TODAY - timedelta(days=5 * 365), end=TODAY,
            min=DATA_START, max=TODAY,
            format='yyyy-mm-dd', separator=' to ',
        ),
        ui.div(
            ui.input_action_button('one_year', '1 year', class_='btn-sm'),
            ui.input_action_button('five_years', '5 years', class_='btn-sm'),
            ui.input_action_button('all_data', 'All', class_='btn-sm'),
            class_='d-flex gap-2',
        ),
        ui.input_radio_buttons(
            'chart_type', 'Chart type',
            {'line': 'Line (close)', 'candle': 'Candlestick'},
            inline=True,
        ),
        ui.input_numeric('ma_short', 'Short moving average (days)', 21, min=2, max=500),
        ui.input_numeric('ma_long', 'Long moving average (days)', 200, min=2, max=1000),
        ui.input_checkbox('log', 'Log scale', False),
        ui.input_action_button('refresh', 'Download data again'),
        title='Options',
        width=300,
    ),
    ui.output_ui('warning'),
    ui.layout_columns(
        ui.value_box('Last close', ui.output_text('last'), ui.output_text('last_date')),
        ui.value_box('Change over the period', ui.output_text('change'), ui.output_text('change_detail')),
        ui.value_box('Period high (close)', ui.output_text('high'), ui.output_text('high_date')),
        fill=False,
    ),
    ui.card(
        ui.card_header(ui.output_text('chart_title', inline=True)),
        ui.output_ui('chart'),
        full_screen=True,
    ),
    # Load the Plotly library once, along with the page (works offline)
    ui.head_content(ui.tags.script(ui.HTML(get_plotlyjs()))),
    title='Quotes dashboard',
)


def server(input, output, session):
    # Period shortcuts
    @reactive.effect
    @reactive.event(input.one_year)
    def _():
        ui.update_date_range('period', start=TODAY - timedelta(days=365), end=TODAY)

    @reactive.effect
    @reactive.event(input.five_years)
    def _():
        ui.update_date_range('period', start=TODAY - timedelta(days=5 * 365), end=TODAY)

    @reactive.effect
    @reactive.event(input.all_data)
    def _():
        ui.update_date_range('period', start=DATA_START, end=TODAY)

    @reactive.calc
    def symbol():
        return yahoo_symbol(input.asset())

    # Download the full history of the chosen asset (and again when "Download data again" is clicked)
    @reactive.calc
    def quotes():
        input.refresh()
        return download_quotes(symbol())

    @reactive.calc
    def is_index():
        return quotes().get('is_index', False)

    def fmt(number):
        """Indexes in points (no decimals); stocks in R$ with cents."""
        return format_number(number) if is_index() else f"R$ {format_number(number, 2)}"

    # Quotes and moving averages, sliced to the chosen period
    @reactive.calc
    def data():
        req('table' in quotes())
        table = quotes()['table'].copy()
        close = table['Close']
        short = int(input.ma_short() or 21)
        long = int(input.ma_long() or 200)

        # The averages are computed over the full history so they are already valid at the start of the period
        table[f'MA{short}'] = close.rolling(short).mean()
        table[f'MA{long}'] = close.rolling(long).mean()

        start, end = input.period()
        req(start and end)
        dates = table.index.date
        table = table[(dates >= start) & (dates <= end)]
        req(not table.empty)
        return table

    @render.ui
    def warning():
        error = quotes().get('error')
        if error == 'not_found':
            return ui.div(
                f'No data found for "{input.asset()}" ({symbol()}). Check the ticker.',
                class_='alert alert-warning',
            )
        if error == 'network':
            return ui.div(
                f'Could not download data for {symbol()}. Check your internet connection and click '
                '"Download data again".',
                class_='alert alert-danger',
            )

    @render.text
    def chart_title():
        asset_data = quotes()
        req('table' in asset_data)
        ticker = symbol().removesuffix('.SA')
        return f"{asset_data['name']} ({ticker}): price and moving averages"

    @render.text
    def last():
        return fmt(data()['Close'].iloc[-1])

    @render.text
    def last_date():
        return f"on {data().index[-1]:%Y-%m-%d}"

    @render.text
    def change():
        c = data()['Close']
        return f"{(c.iloc[-1] / c.iloc[0] - 1) * 100:+.1f}%"

    @render.text
    def change_detail():
        c = data()['Close']
        text = f"from {fmt(c.iloc[0])} to {fmt(c.iloc[-1])}"
        return f"{text} points" if is_index() else text

    @render.text
    def high():
        return fmt(data()['Close'].max())

    @render.text
    def high_date():
        return f"on {data()['Close'].idxmax():%Y-%m-%d}"

    @render.ui
    def chart():
        table = data()
        decimals = 0 if is_index() else 2
        number_format = f',.{decimals}f'
        figure = go.Figure()

        if input.chart_type() == 'candle':
            figure.add_trace(go.Candlestick(
                x=table.index,
                open=table['Open'], high=table['High'],
                low=table['Low'], close=table['Close'],
                name=symbol().removesuffix('.SA'),
                increasing_line_color='#26a69a', decreasing_line_color='#ef5350',
                # Text of the box shown on hover
                text=[
                    f"Open: {fmt(o)}<br>High: {fmt(h)}<br>Low: {fmt(l)}<br>Close: {fmt(c)}"
                    for o, h, l, c in zip(table['Open'], table['High'], table['Low'], table['Close'])
                ],
                hoverinfo='text',
            ))
        else:
            figure.add_trace(go.Scatter(
                x=table.index, y=table['Close'], name='Close', mode='lines',
                line=dict(width=1.8), hovertemplate=f'%{{y:{number_format}}}',
            ))

        # Moving averages (the last two columns of the table)
        for column, color in zip(table.columns[-2:], ['#ff7f0e', '#555555']):
            figure.add_trace(go.Scatter(
                x=table.index, y=table[column], name=column, mode='lines',
                line=dict(width=1.2, dash='dash', color=color), hovertemplate=f'%{{y:{number_format}}}',
            ))
        figure.update_layout(
            template='plotly_white',
            hovermode='x unified',
            xaxis_title='Date',
            xaxis_hoverformat='%Y-%m-%d',
            xaxis_rangeslider_visible=False,  # candlesticks add an extra slider below; we don't need it
            yaxis_title='Points' if is_index() else 'Price (R$)',
            yaxis_type='log' if input.log() else 'linear',
            yaxis_tickformat=number_format,
            legend=dict(orientation='h', x=0, y=1.08),
            margin=dict(l=10, r=10, t=40, b=10),
        )
        return ui.HTML(figure.to_html(full_html=False, include_plotlyjs=False))


app = App(app_ui, server)

if __name__ == '__main__':
    from shiny import run_app
    run_app(app, launch_browser=True)
