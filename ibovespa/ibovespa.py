#!/usr/bin/env python3
"""Painel interativo de cotações (Ibovespa ou um papel da B3), feito com Shiny.

Para abrir: py ibovespa.py  (o painel abre no navegador)
Para fechar: feche a janela do terminal ou aperte Ctrl+C nela.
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


def garantir_pacote(nome_import, nome_pip=None):
    """Importa o módulo; se não estiver instalado, instala com pip e importa de novo."""
    try:
        return importlib.import_module(nome_import)
    except ImportError:
        nome_pip = nome_pip or nome_import.split('.')[0]
        print(f"Instalando {nome_pip}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", nome_pip])
        importlib.invalidate_caches()
        return importlib.import_module(nome_import)


pd = garantir_pacote('pandas')
go = garantir_pacote('plotly.graph_objects', 'plotly')
garantir_pacote('shiny')
from plotly.offline import get_plotlyjs  # noqa: E402

from shiny import App, reactive, render, req, ui  # noqa: E402

INICIO_DADOS = date(2000, 1, 1)
HOJE = date.today()


def codigo_yahoo(texto):
    """Converte o que a pessoa digitou no código usado pelo Yahoo Finanças.

    IBOV (ou vazio) vira ^BVSP; um papel da B3 como PETR4 vira PETR4.SA;
    códigos que já têm ponto ou começam com ^ (ex.: AAPL.MX, ^GSPC) ficam como estão.
    """
    texto = (texto or '').strip().upper()
    if texto in ('', 'IBOV', 'IBOVESPA', 'BVSP'):
        return '^BVSP'
    if '.' in texto or texto.startswith('^'):
        return texto
    return f'{texto}.SA'


def baixar_cotacoes(simbolo, tentativas=3):
    """Baixa abertura, máxima, mínima e fechamento diários direto da API de gráficos do Yahoo Finanças.

    Devolve um dicionário: com 'tabela', 'nome' e 'indice' quando dá certo, ou com 'erro'
    ('nao_encontrado' ou 'rede') quando falha. O Yahoo às vezes falha, então tenta de novo.
    """
    inicio = int(datetime(INICIO_DADOS.year, INICIO_DADOS.month, INICIO_DADOS.day, tzinfo=timezone.utc).timestamp())
    url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(simbolo)}'
           f'?period1={inicio}&period2=9999999999&interval=1d')
    for _ in range(tentativas):
        try:
            resposta = json.load(urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
            resultado = resposta['chart']['result'][0]
            meta = resultado.get('meta', {})
            if not resultado.get('timestamp'):
                return {'erro': 'nao_encontrado'}
            datas = (pd.to_datetime(resultado['timestamp'], unit='s', utc=True)
                     .tz_convert('America/Sao_Paulo').tz_localize(None).normalize())
            cotacao = resultado['indicators']['quote'][0]
            tabela = pd.DataFrame({
                'Abertura': cotacao['open'],
                'Máxima': cotacao['high'],
                'Mínima': cotacao['low'],
                'Fechamento': cotacao['close'],
            }, index=datas, dtype=float).dropna(subset=['Fechamento'])
            if not tabela.empty:
                return {
                    'tabela': tabela[~tabela.index.duplicated(keep='last')],
                    'nome': meta.get('longName') or meta.get('shortName') or simbolo,
                    'indice': meta.get('instrumentType') == 'INDEX',
                }
        except HTTPError as erro:
            if erro.code == 404:  # o Yahoo não conhece esse código: não adianta tentar de novo
                return {'erro': 'nao_encontrado'}
            print(f"Falha ao baixar {simbolo}: {erro}")
        except Exception as erro:
            print(f"Falha ao baixar {simbolo}: {erro}")
        time.sleep(3)
    return {'erro': 'rede'}


def numero_br(valor, casas=0):
    """Formata um número no padrão brasileiro: 123.456 ou 1.234,56"""
    return f"{valor:,.{casas}f}".replace(',', '_').replace('.', ',').replace('_', '.')


app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.input_text('ativo', 'Ativo', value='IBOV', placeholder='IBOV, PETR4, VALE3...', update_on='blur'),
        ui.p('Digite o código e aperte Enter. IBOV é o Ibovespa.', class_='text-muted small mt-n2'),
        ui.input_date_range(
            'periodo', 'Período',
            start=HOJE - timedelta(days=5 * 365), end=HOJE,
            min=INICIO_DADOS, max=HOJE,
            format='dd/mm/yyyy', language='pt-BR', separator=' até ',
        ),
        ui.div(
            ui.input_action_button('um_ano', '1 ano', class_='btn-sm'),
            ui.input_action_button('cinco_anos', '5 anos', class_='btn-sm'),
            ui.input_action_button('tudo', 'Tudo', class_='btn-sm'),
            class_='d-flex gap-2',
        ),
        ui.input_radio_buttons(
            'tipo', 'Tipo de gráfico',
            {'linha': 'Linha (fechamento)', 'candle': 'Candle'},
            inline=True,
        ),
        ui.input_numeric('mm_curta', 'Média móvel curta (dias)', 21, min=2, max=500),
        ui.input_numeric('mm_longa', 'Média móvel longa (dias)', 200, min=2, max=1000),
        ui.input_checkbox('log', 'Escala logarítmica', False),
        ui.input_action_button('atualizar', 'Baixar dados de novo'),
        title='Opções',
        width=300,
    ),
    ui.output_ui('aviso'),
    ui.layout_columns(
        ui.value_box('Último fechamento', ui.output_text('ultimo'), ui.output_text('data_ultimo')),
        ui.value_box('Variação no período', ui.output_text('variacao'), ui.output_text('variacao_detalhe')),
        ui.value_box('Máxima no período', ui.output_text('maxima'), ui.output_text('data_maxima')),
        fill=False,
    ),
    ui.card(
        ui.card_header(ui.output_text('titulo', inline=True)),
        ui.output_ui('grafico'),
        full_screen=True,
    ),
    # Carrega a biblioteca do Plotly uma vez só, junto com a página (funciona sem internet)
    ui.head_content(ui.tags.script(ui.HTML(get_plotlyjs()))),
    title='Painel de cotações',
)


def server(input, output, session):
    # Atalhos de período
    @reactive.effect
    @reactive.event(input.um_ano)
    def _():
        ui.update_date_range('periodo', start=HOJE - timedelta(days=365), end=HOJE)

    @reactive.effect
    @reactive.event(input.cinco_anos)
    def _():
        ui.update_date_range('periodo', start=HOJE - timedelta(days=5 * 365), end=HOJE)

    @reactive.effect
    @reactive.event(input.tudo)
    def _():
        ui.update_date_range('periodo', start=INICIO_DADOS, end=HOJE)

    @reactive.calc
    def simbolo():
        return codigo_yahoo(input.ativo())

    # Baixa a série inteira do ativo escolhido (e de novo quando o botão "Baixar dados de novo" é apertado)
    @reactive.calc
    def cotacoes():
        input.atualizar()
        return baixar_cotacoes(simbolo())

    @reactive.calc
    def eh_indice():
        return cotacoes().get('indice', False)

    def valor(numero):
        """Índices em pontos (sem centavos); ações em R$ com centavos."""
        return numero_br(numero) if eh_indice() else f"R$ {numero_br(numero, 2)}"

    # Cotações e médias móveis, recortadas no período escolhido
    @reactive.calc
    def dados():
        req('tabela' in cotacoes())
        tabela = cotacoes()['tabela'].copy()
        serie = tabela['Fechamento']
        curta = int(input.mm_curta() or 21)
        longa = int(input.mm_longa() or 200)

        # As médias são calculadas na série inteira para já começarem válidas no início do período
        tabela[f'MM{curta}'] = serie.rolling(curta).mean()
        tabela[f'MM{longa}'] = serie.rolling(longa).mean()

        inicio, fim = input.periodo()
        req(inicio and fim)
        datas = tabela.index.date
        tabela = tabela[(datas >= inicio) & (datas <= fim)]
        req(not tabela.empty)
        return tabela

    @render.ui
    def aviso():
        erro = cotacoes().get('erro')
        if erro == 'nao_encontrado':
            return ui.div(
                f'Não encontrei dados para "{input.ativo()}" ({simbolo()}). Confira o código do papel.',
                class_='alert alert-warning',
            )
        if erro == 'rede':
            return ui.div(
                f'Não foi possível baixar os dados de {simbolo()}. Verifique a internet e clique em '
                '"Baixar dados de novo".',
                class_='alert alert-danger',
            )

    @render.text
    def titulo():
        dados_ativo = cotacoes()
        req('tabela' in dados_ativo)
        codigo = simbolo().removesuffix('.SA')
        return f"{dados_ativo['nome']} ({codigo}): cotação e médias móveis"

    @render.text
    def ultimo():
        return valor(dados()['Fechamento'].iloc[-1])

    @render.text
    def data_ultimo():
        return f"em {dados().index[-1]:%d/%m/%Y}"

    @render.text
    def variacao():
        f = dados()['Fechamento']
        return f"{(f.iloc[-1] / f.iloc[0] - 1) * 100:+.1f}%".replace('.', ',')

    @render.text
    def variacao_detalhe():
        f = dados()['Fechamento']
        texto = f"de {valor(f.iloc[0])} para {valor(f.iloc[-1])}"
        return f"{texto} pontos" if eh_indice() else texto

    @render.text
    def maxima():
        return valor(dados()['Fechamento'].max())

    @render.text
    def data_maxima():
        return f"em {dados()['Fechamento'].idxmax():%d/%m/%Y}"

    @render.ui
    def grafico():
        tabela = dados()
        casas = 0 if eh_indice() else 2
        formato = f',.{casas}f'
        figura = go.Figure()

        if input.tipo() == 'candle':
            figura.add_trace(go.Candlestick(
                x=tabela.index,
                open=tabela['Abertura'], high=tabela['Máxima'],
                low=tabela['Mínima'], close=tabela['Fechamento'],
                name=simbolo().removesuffix('.SA'),
                increasing_line_color='#26a69a', decreasing_line_color='#ef5350',
                # Texto da caixa que aparece ao passar o mouse, em português
                text=[
                    f"Abertura: {valor(a)}<br>Máxima: {valor(h)}<br>Mínima: {valor(l)}<br>Fechamento: {valor(c)}"
                    for a, h, l, c in zip(tabela['Abertura'], tabela['Máxima'], tabela['Mínima'], tabela['Fechamento'])
                ],
                hoverinfo='text',
            ))
        else:
            figura.add_trace(go.Scatter(
                x=tabela.index, y=tabela['Fechamento'], name='Fechamento', mode='lines',
                line=dict(width=1.8), hovertemplate=f'%{{y:{formato}}}',
            ))

        # Médias móveis (as duas últimas colunas da tabela)
        for coluna, cor in zip(tabela.columns[-2:], ['#ff7f0e', '#555555']):
            figura.add_trace(go.Scatter(
                x=tabela.index, y=tabela[coluna], name=coluna, mode='lines',
                line=dict(width=1.2, dash='dash', color=cor), hovertemplate=f'%{{y:{formato}}}',
            ))
        figura.update_layout(
            template='plotly_white',
            hovermode='x unified',
            separators=',.',  # vírgula decimal, ponto de milhar
            xaxis_title='Data',
            xaxis_hoverformat='%d/%m/%Y',
            xaxis_rangeslider_visible=False,  # o candle cria uma barra extra embaixo; não precisamos dela
            yaxis_title='Pontos' if eh_indice() else 'Preço (R$)',
            yaxis_type='log' if input.log() else 'linear',
            yaxis_tickformat=formato,
            legend=dict(orientation='h', x=0, y=1.08),
            margin=dict(l=10, r=10, t=40, b=10),
        )
        return ui.HTML(figura.to_html(full_html=False, include_plotlyjs=False, config={'locale': 'pt-BR'}))


app = App(app_ui, server)

if __name__ == '__main__':
    from shiny import run_app
    run_app(app, launch_browser=True)
