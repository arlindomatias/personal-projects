#!/usr/bin/env python3
import importlib
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from datetime import datetime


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
BeautifulSoup = garantir_pacote('bs4', 'beautifulsoup4').BeautifulSoup
garantir_pacote('openpyxl')  # usado pelo pandas para salvar o Excel

### Criar tabela geral de indicadores com dados do fundamentus

URL_RESULTADO = 'https://fundamentus.com.br/resultado.php'


def baixar_tabela(url, tentativas=5):
    """Baixa a tabela 'resultado' do Fundamentus.

    O site às vezes devolve uma página vazia; nesse caso, espera e tenta de novo.
    """
    for tentativa in range(tentativas):
        html = urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'})).read()
        tabela = BeautifulSoup(html, 'html.parser').find('table', {'id': 'resultado'})
        if tabela is not None:
            return tabela
        time.sleep(3)
    sys.exit(f"O Fundamentus não devolveu a tabela de {url} depois de {tentativas} tentativas. Tente de novo mais tarde.")


# Extrair tabela principal
tabela = baixar_tabela(URL_RESULTADO)
linhas = tabela.find('tbody').find_all('tr')
nomes_colunas = [th.get_text(strip=True) for th in tabela.find('thead').find_all('th')]

# Coletar dados básicos
todos_papeis = []
for linha in linhas:
    colunas = linha.find_all('td')
    dados = [c.get_text(strip=True) for c in colunas]
    todos_papeis.append(dados)

df = pd.DataFrame(todos_papeis, columns=nomes_colunas)

# Converter strings para float
def str_para_float(x):
    if isinstance(x, str):
        x = x.replace('.', '').replace(',', '.').replace('%', '')
        try:
            return float(x)
        except:
            return x
    return x

for col in df.columns[1:]:
    df[col] = df[col].apply(str_para_float)

### Fórmula Mágica ("The Little Book That Beats the Market", Joel Greenblatt)

# Liquidez mínima: volume médio diário negociado nos últimos 2 meses, em R$
LIQUIDEZ_MINIMA = 1_000_000

# Setores excluídos pelo livro: financeiras (EV e EBIT não fazem sentido para elas)
# e utilities (preços regulados). Os números são os códigos de setor do Fundamentus.
SETORES_EXCLUIDOS = {
    2: 'Água e Saneamento',
    14: 'Energia Elétrica',
    17: 'Gás',
    20: 'Intermediários Financeiros',
    31: 'Previdência e Seguros',
    35: 'Securitizadoras de Recebíveis',
    37: 'Serviços Financeiros Diversos',
}

papeis_excluidos = set()
for codigo, nome in SETORES_EXCLUIDOS.items():
    tabela_setor = baixar_tabela(f'{URL_RESULTADO}?setor={codigo}')
    papeis_setor = [tr.find('td').get_text(strip=True) for tr in tabela_setor.find('tbody').find_all('tr')]
    print(f"Excluindo {len(papeis_setor)} papéis do setor {nome}")
    papeis_excluidos.update(papeis_setor)
    time.sleep(1)  # pausa para não sobrecarregar o site

# Filtros: fora dos setores excluídos, EBIT positivo (EV/EBIT > 0) e liquidez suficiente
df = df[
    ~df['Papel'].isin(papeis_excluidos)
    & (df['EV/EBIT'] > 0)
    & (df['Liq.2meses'] >= LIQUIDEZ_MINIMA)
].copy()

# Criar colunas de ranking
# Preço: quanto menor o EV/EBIT, mais barata (equivale ao maior EBIT/EV do livro)
df['classificação EV/EBIT'] = df['EV/EBIT'].rank(method='min', ascending=True).astype(int)
# Qualidade: quanto maior o ROIC, mais rentável
df['classificação ROIC'] = df['ROIC'].rank(method='min', ascending=False).astype(int)
df['ranking combinado'] = df['classificação EV/EBIT'] + df['classificação ROIC']
df = df.sort_values('ranking combinado')

# Coloca o papel como índice
df = df.set_index('Papel')

# Exportar para excel
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
out_xlsx = f"fundamentus_{timestamp}.xlsx"
df.to_excel(out_xlsx)
print(f"Excel salvo em {out_xlsx}")
