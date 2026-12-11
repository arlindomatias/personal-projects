# ibovespa

Dois scripts em Python para acompanhar a bolsa brasileira.

## fundamentus.py — ranking da Fórmula Mágica

Baixa os indicadores de todas as ações do [Fundamentus](https://fundamentus.com.br) e monta um ranking
inspirado na Fórmula Mágica do livro *The Little Book That Beats the Market*, de Joel Greenblatt:

- **Preço:** classifica pelo EV/EBIT (quanto menor, melhor).
- **Qualidade:** classifica pelo ROIC (quanto maior, melhor).
- **Ranking combinado:** soma das duas classificações.

Ficam de fora:

- empresas com EBIT negativo;
- papéis com liquidez média abaixo de R$ 1 milhão por dia (variável `LIQUIDEZ_MINIMA`);
- bancos, seguradoras e outras financeiras, e empresas de energia, gás e saneamento
  (setores definidos em `SETORES_EXCLUIDOS`).

O resultado é salvo em `fundamentus_AAAAMMDD_HHMMSS.xlsx`, na pasta do script.

## ibovespa.py — painel interativo de cotações

Painel feito com [Shiny para Python](https://shiny.posit.co/py/) que abre no navegador:

- Ibovespa ou qualquer papel da B3 (digite o código, como `PETR4`, e aperte Enter);
- gráfico de linha do fechamento ou de candles;
- duas médias móveis com número de dias ajustável;
- escolha do período, com atalhos para 1 ano, 5 anos e todo o histórico (desde 2000);
- escala logarítmica opcional.

Os dados vêm da API de gráficos do Yahoo Finanças. Os preços são ajustados por desdobramentos,
mas não por dividendos.

## Como usar

É preciso ter o Python 3 instalado. Os pacotes que faltarem são instalados automaticamente
na primeira execução.

No Windows, dê dois cliques em `fundamentus.bat` ou `ibovespa.bat`. Ou, no terminal:

```
py fundamentus.py
py ibovespa.py
```

No painel, a janela do terminal precisa ficar aberta enquanto você o usa; feche-a para encerrar.

## Aviso

Estes scripts são uma ferramenta de estudo e não constituem recomendação de investimento.
