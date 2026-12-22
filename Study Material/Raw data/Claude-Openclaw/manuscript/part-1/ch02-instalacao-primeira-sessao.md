# Capítulo 02 — Instalação, ambientes e primeira sessão

> **Objetivos do capítulo:**
> - Escolher a superfície mais adequada (terminal, IDE, desktop ou web) para cada tipo de trabalho.
> - Instalar o Claude Code, autenticar-se e verificar se a instalação está saudável.
> - Reconhecer os elementos de uma sessão: o *prompt*, as ações do agente e os pedidos de permissão.
> - Conduzir uma primeira sessão que cria o esqueleto do projeto de exemplo.
> - Conferir, com as próprias mãos, o que o agente fez.
>
> **Pré-requisitos:** Capítulo 01; um terminal com Bash e o Git instalados.
>
> **Projeto de exemplo:** `ch02-start` (apenas os dados) → `ch02-end`.

## Introdução

No Capítulo 01 você viu, em linhas gerais, como um agente trabalha: lê, planeja, age e verifica. Agora é hora de colocar isso para rodar no seu computador.

Este capítulo tem duas metades. A primeira é de preparação: onde o Claude Code roda, como instalá-lo, como fazer login e como saber se está tudo funcionando. A segunda é prática: você vai abrir a sua primeira sessão e, com ela, criar o primeiro script do **projeto de exemplo** que acompanha o livro inteiro.

Uma observação antes de começar. Instalação é a parte mais volátil de qualquer livro técnico: comandos de instalação, planos de assinatura e requisitos mudam com frequência. Por isso, os detalhes que tendem a envelhecer rápido aparecem em quadros **Na prática**, com a data em que foram verificados. A referência atualizada fica no Apêndice A. Se algo aqui não bater com o que você vê na tela, confie na documentação oficial, cujo endereço está no fim do capítulo.

## Onde o Claude Code roda

O Claude Code não é um programa único com uma única cara. Segundo a documentação oficial, ele roda em várias **superfícies**: no terminal, em extensões para IDEs, num aplicativo de desktop e na web. A documentação também destaca um ponto importante: todas se conectam ao mesmo mecanismo. Os arquivos `CLAUDE.md`, as configurações e as integrações do seu projeto valem em qualquer uma delas.

Em outras palavras, escolher uma superfície é escolher **a janela pela qual você acompanha o trabalho**, não um agente diferente. Uma visão geral:

| Superfície | Como se acessa | Quando costuma ser a melhor escolha |
|------------|----------------|-------------------------------------|
| **Terminal (CLI)** | Comando `claude` no terminal | Quando você quer ver com transparência cada comando executado; scripts, servidores, pipelines de dados; trabalho remoto via SSH |
| **Extensão para VS Code** | Extensão instalada no editor | Quando você quer revisar *diffs* e planos dentro do editor e manter várias conversas em abas |
| **Plugin para JetBrains** | Plugin instalado na IDE (IntelliJ IDEA, PyCharm etc.) | Quando a sua rotina já gira em torno de uma IDE JetBrains |
| **Aplicativo de desktop** | Aplicativo instalado no sistema, aba *Code* | Quando você prefere uma interface gráfica e não quer usar o terminal |
| **Web** | Navegador, a partir de uma conta Claude conectada ao GitHub | Quando a tarefa roda bem sem acompanhamento constante, em repositórios que você nem tem localmente, ou em paralelo |

Algumas diferenças práticas merecem atenção:

- **Terminal e IDEs trabalham no seu computador.** O agente lê e altera os arquivos da sua máquina, com as ferramentas que você tem instaladas. É o modelo que vamos usar na maior parte do livro.
- **A web trabalha na nuvem.** A documentação descreve uma sessão na web como uma sessão que roda "em infraestrutura de nuvem em vez da sua máquina". O agente trabalha numa cópia do repositório, e não nos arquivos do seu disco. Isso é ótimo para tarefas paralelas e independentes, mas significa que as configurações e ferramentas locais não estão disponíveis da mesma forma. Voltaremos à execução na nuvem na Parte II (ver Capítulos 21 e 27).
- **O plugin para JetBrains depende do terminal.** Segundo a documentação, ele exige que a versão de terminal esteja instalada antes. Já a extensão para VS Code traz a própria cópia do programa. O aplicativo de desktop também já inclui o Claude Code.

> **Na prática:** neste livro, quase todos os exemplos usam o **terminal**. Há dois motivos. O primeiro é didático: o terminal mostra cada leitura, cada comando e cada pedido de permissão de forma explícita, o que ajuda a entender o ciclo de trabalho do agente. O segundo é que o projeto de exemplo é um *pipeline* de dados escrito principalmente em Bash, e o terminal é o habitat natural desse tipo de trabalho. Tudo o que você aprender aqui vale para as outras superfícies.

## Instalação e autenticação

### Antes de instalar: requisitos e sistema operacional

O Claude Code funciona em macOS, Linux e Windows. Você vai precisar de uma conexão com a internet e de uma conta com acesso ao Claude Code (mais sobre isso adiante). O Git é tecnicamente opcional, mas, neste livro, é obrigatório: ele é a sua rede de segurança (ver Capítulos 01 e 10).

No **Windows**, há uma decisão a tomar antes de instalar. O Claude Code pode rodar de forma nativa no Windows ou dentro do **WSL** (*Windows Subsystem for Linux*, um ambiente Linux integrado ao Windows). Como este livro dá prioridade a scripts em Bash, recomendamos uma destas duas opções:

- **WSL 2:** você instala e executa o Claude Code dentro do terminal do WSL, como se estivesse no Linux. Todos os exemplos do livro funcionam da mesma forma.
- **Windows nativo com Git for Windows:** o pacote Git for Windows inclui o Git Bash. Segundo a documentação, é ele que permite ao Claude Code usar a ferramenta de Bash no Windows nativo. Sem ele, o agente executa comandos pelo PowerShell, e os scripts do livro não vão funcionar como descrito.

> **Na prática:** verificado em 2026-11-11 na documentação oficial. Requisitos mínimos: macOS 13.0 ou posterior; Windows 10 1809 ou posterior (ou Windows Server 2019 ou posterior); Ubuntu 20.04 ou posterior, Debian 10 ou posterior ou Alpine Linux 3.19 ou posterior; 4 GB de RAM ou mais; processador x64 ou ARM64. Shells suportados: Bash, Zsh, PowerShell ou CMD. No WSL, você deve instalar e iniciar o `claude` dentro do terminal do WSL, e não pelo PowerShell ou pelo CMD. Requisitos mudam; confira o Apêndice A.

### Instalando

A documentação oferece vários métodos de instalação: um instalador nativo (o recomendado), gerenciadores de pacotes como Homebrew, WinGet, apt, dnf e apk, e o npm. A escolha muda pouco o resultado, mas tem um efeito prático: segundo a documentação, **instalações nativas se atualizam sozinhas em segundo plano**, enquanto as feitas por gerenciadores de pacotes não se atualizam automaticamente por padrão.

> **Na prática:** comandos do instalador nativo, verificados em 2026-11-11 na documentação oficial. No macOS, Linux ou WSL:
>
> ```bash
> curl -fsSL https://claude.ai/install.sh | bash
> ```
>
> No Windows, pelo PowerShell:
>
> ```powershell
> irm https://claude.ai/install.ps1 | iex
> ```
>
> Os comandos para Homebrew, WinGet, gerenciadores de pacotes do Linux e npm estão no Apêndice A. Se usar o npm, a documentação pede Node.js 22 ou posterior e desaconselha `sudo npm install -g`.

> **Atenção:** o comando acima baixa um script da internet e o executa imediatamente. É a forma oficial de instalação, mas vale o hábito: só rode comandos do tipo `curl ... | bash` copiados de fontes oficiais, nunca de um fórum, de um vídeo ou de uma mensagem de terceiros. Esse cuidado volta, com mais força, no Capítulo 11.

### Verificando a instalação

Depois de instalar, abra um **novo** terminal (para que o sistema encontre o programa recém-instalado) e peça a versão:

```bash
claude --version
```

Uma instalação saudável responde com um número de versão. No computador em que este capítulo foi escrito, a saída foi:

```text
2.1.322 (Claude Code)
```

A sua versão provavelmente será outra. O que importa é receber um número, e não uma mensagem de erro. Para um diagnóstico mais completo, há um comando que, segundo a documentação, imprime informações sobre a instalação e as configurações **sem iniciar uma sessão**:

```bash
claude doctor
```

Vale guardar esse comando: ele é o primeiro passo quando algo parece estranho.

### Autenticando

Para usar o Claude Code, você precisa de uma conta com acesso a ele. As opções mais comuns são uma assinatura do Claude (individual ou de equipe), uma conta no Claude Console (a plataforma para desenvolvedores, com cobrança por uso) ou um provedor de nuvem configurado pela sua organização.

O login acontece na primeira vez que você inicia o programa. A documentação descreve o fluxo assim: você roda `claude` no terminal, e o Claude Code abre uma janela do navegador para você fazer login. Se o navegador não abrir sozinho (por exemplo, numa máquina remota acessada por SSH), você pode copiar o endereço de login e abri-lo em outro lugar. Quando tudo dá certo, o terminal mostra uma mensagem de sucesso.

> **Na prática:** verificado em 2026-11-11 na documentação oficial. O Claude Code exigia uma conta Pro, Max, Ultra, Team, Enterprise ou Console. O plano gratuito do claude.ai **não** incluía o Claude Code. Também era possível usar provedores de terceiros, como Amazon Bedrock, Google Cloud e Microsoft Foundry. No primeiro login, se o navegador não abrir, tecle `c` para copiar o endereço de login. Para trocar de conta depois, use `/login` dentro de uma sessão; para sair, `/logout`. Planos e nomes mudam com frequência; confira o Apêndice A.

> **Atenção:** as credenciais ficam guardadas no seu computador. No macOS, ficam no Keychain do sistema; no Linux e no Windows, num arquivo dentro da pasta `.claude` do seu usuário. Trate essa pasta como você trata suas chaves SSH: não a copie para repositórios, não a compartilhe e não a envie em mensagens. O Capítulo 11 trata de segredos com mais detalhe.

## Anatomia de uma sessão

Uma **sessão** é uma conversa de trabalho com o agente, dentro de uma pasta. Tudo começa com dois comandos:

```bash
cd caminho/para/o/projeto
claude
```

A pasta de onde você inicia o programa importa: ela define o **diretório de trabalho** da sessão, ou seja, o lugar onde o agente vai ler, buscar e editar. Abrir uma sessão na pasta errada (na sua pasta pessoal inteira, por exemplo) é um erro comum no começo e dá ao agente um campo de visão muito maior do que o necessário.

Ao iniciar, a tela mostra, acima do campo de digitação, a versão do programa, o modelo em uso e o diretório de trabalho. Dali em diante, a sessão alterna entre quatro tipos de elemento.

**1. O seu pedido.** O texto que você digita no campo de entrada. Ele é o *prompt* (a instrução dada ao modelo). Pode ser uma pergunta ("o que este projeto faz?"), uma tarefa ("crie um script que...") ou uma correção ("não, use awk em vez de Python").

**2. As ações do agente.** Enquanto trabalha, o agente mostra o que está fazendo: quais arquivos lê, quais buscas faz, quais comandos executa e quais edições propõe. É aqui que você acompanha o ciclo ler–planejar–agir–verificar em tempo real.

**3. Os pedidos de permissão.** Antes de certas ações, o agente para e pergunta se pode prosseguir. Dependendo do modo de permissão em uso, isso acontece antes de editar arquivos, de executar comandos ou de ambos. Você pode aprovar, recusar ou recusar explicando o que prefere. Os pedidos de permissão são o seu principal ponto de controle no dia a dia.

**4. A resposta final.** Ao terminar (ou ao precisar de uma decisão sua), o agente resume o que fez e devolve a palavra a você.

Além do texto livre, o campo de entrada aceita **comandos de barra** (*slash commands*): comandos que começam com `/` e controlam a própria sessão, em vez de serem enviados como pedido ao modelo.

> **Na prática:** comandos e atalhos verificados em 2026-11-11 no guia rápido da documentação oficial. `/help` mostra os comandos disponíveis; `/clear` começa uma conversa nova; `/resume` retoma uma conversa anterior; `/exit` (ou `Ctrl+D` duas vezes) encerra o programa. `Esc` interrompe o agente; `Shift+Tab` alterna entre os modos de permissão. Dois atalhos de linha de comando úteis: `claude -c` continua a conversa mais recente e `claude -p "pergunta"` faz uma consulta única e sai (este último é tema do Capítulo 23). A lista completa fica no Apêndice A.

> **Dica:** nos primeiros dias, leia cada pedido de permissão antes de aprovar, mesmo quando parecer óbvio. É o jeito mais rápido de entender *como* o agente trabalha, quais comandos ele costuma usar e onde estão os riscos. A confiança vem depois, calibrada pela experiência (ver Capítulo 11).

## O projeto de exemplo: um pipeline de dados de saúde

Antes da primeira sessão, conheça o projeto que vai crescer ao longo do livro: o `pipeline-saude`, um pequeno *pipeline* de análise de dados de saúde pública. Um *pipeline* é uma sequência de etapas em que a saída de uma vira a entrada da seguinte: obter os dados, limpar, analisar e gerar um relatório.

Os dados vêm do **Banco Mundial** (World Bank Open Data), que publica indicadores de desenvolvimento de quase todos os países. Vamos usar três indicadores de saúde, de 2000 a 2023:

| Arquivo | Indicador | Fonte original indicada pelo Banco Mundial |
|---------|-----------|---------------------------------------------|
| `SP.DYN.LE00.IN.csv` | Expectativa de vida ao nascer (anos) | Divisão de População da ONU; institutos nacionais de estatística |
| `SH.IMM.MEAS.csv` | Vacinação contra sarampo (% das crianças de 12 a 23 meses) | OMS e UNICEF |
| `SH.MED.PHYS.ZS.csv` | Médicos por 1.000 habitantes | — |

Há ainda um quarto arquivo, `countries.csv`, com a região e o nível de renda de cada país. Todos os arquivos estão em `data/raw/` e usam um formato simples, com uma linha por país e por ano:

```text
country_name,iso3,year,value
"Africa Eastern and Southern","AFE","2023",65.1462279163724
"Africa Eastern and Southern","AFE","2022",64.4871517904367
```

Os dados são públicos, agregados por país e ano, e não contêm informações sobre pessoas. Eles são distribuídos pelo Banco Mundial sob a licença Creative Commons Atribuição 4.0 (CC BY 4.0), que permite reutilizá-los desde que a fonte seja citada. O arquivo `data/ATTRIBUTION.md` traz a atribuição exigida e descreve as transformações feitas na extração: os dados foram obtidos pela API do Banco Mundial em 2026-11-11 e convertidos para CSV, sem alteração de valores.

> **Na prática:** usamos uma **cópia fixa** dos dados, e não a versão viva do site, por um motivo simples: o Banco Mundial revisa as séries periodicamente, e um livro precisa de resultados reproduzíveis. Os números que você vai ver nas saídas deste livro correspondem a essa cópia. A coleta direta pela API do Banco Mundial entra no projeto no Capítulo 19.

### Preparando a pasta

Comece obtendo o estado inicial do projeto, `ch02-start`, que contém apenas a pasta `data/`. Em seguida, transforme a pasta num repositório Git: assim, tudo o que o agente fizer poderá ser comparado e, se preciso, desfeito.

```bash
mkdir pipeline-saude
cd pipeline-saude
# copie para cá a pasta data/ do estado ch02-start do projeto de exemplo
git init
git add .
git commit -m "Add raw World Bank data"
```

<!-- TODO: verify — add the public URL of the book repository and the exact command to get the ch02-start state once the repository is published. -->

Confira se a estrutura ficou assim:

```text
pipeline-saude/
└── data/
    ├── ATTRIBUTION.md
    └── raw/
        ├── SH.IMM.MEAS.csv
        ├── SH.MED.PHYS.ZS.csv
        ├── SP.DYN.LE00.IN.csv
        └── countries.csv
```

> **Atenção:** faça o *commit* inicial **antes** de abrir a primeira sessão. Ele é o ponto de partida limpo com o qual você vai comparar o trabalho do agente na seção "Lendo o que o agente fez".

## Primeira sessão guiada

Com a pasta pronta, abra a sessão dentro dela:

```bash
cd pipeline-saude
claude
```

Se for a primeira vez, o programa pedirá login (veja a seção anterior). Ao entrar, o Claude Code pode perguntar se você confia nos arquivos da pasta. Como a pasta é sua e foi criada agora, pode confirmar. <!-- TODO: verify — exact first-run folder trust prompt wording and behavior -->

### Primeiro passo: perguntar antes de pedir

Um bom hábito é começar uma sessão num projeto novo (ou desconhecido) com uma **pergunta**, e não com uma tarefa. Isso força a etapa de leitura e mostra se o agente entendeu o terreno antes de mexer em qualquer coisa:

```text
O que há nesta pasta? Descreva os arquivos de dados: colunas, quantidade
de linhas e qualquer coisa estranha que você notar. Não altere nada.
```

A frase "Não altere nada" deixa explícito que, por enquanto, você quer só leitura. O agente vai abrir alguns arquivos, talvez executar comandos de contagem como `wc -l` ou `head`, e responder. Uma boa resposta mencionaria, entre outras coisas, que os arquivos têm o mesmo formato, que há agregados regionais (como "Africa Eastern and Southern") misturados aos países e que há valores ausentes.

Leia a resposta com espírito crítico. Ela está de acordo com o que você mesmo vê ao abrir os arquivos? Se o agente afirmar algo que você não consegue confirmar, pergunte de onde veio a informação.

### Segundo passo: a primeira tarefa

Agora peça a primeira contribuição concreta ao projeto: um script em Bash que resume um arquivo de indicador. Repare na estrutura do pedido. Ela antecipa o que o Capítulo 03 vai ensinar: objetivo, contexto, restrições e critério de pronto.

```text
Crie um script Bash em scripts/summary.sh que receba o caminho de um
arquivo de indicador (como data/raw/SP.DYN.LE00.IN.csv) e imprima um
resumo com: número de linhas de dados, número de códigos ISO3 distintos,
quantas linhas não têm código ISO3, o intervalo de anos e quantos valores
estão ausentes (com a porcentagem).

Restrições: use só Bash e awk, sem Python. Atenção: alguns nomes de
países têm vírgula, como "Korea, Rep.". O script deve mostrar uma
mensagem de uso se for chamado sem argumentos e falhar com mensagem clara
se o arquivo não existir.

Quando terminar, rode o script nos três arquivos de indicadores e mostre
a saída. Crie também um README.md curto explicando como usar o script.
```

A partir daqui, a sessão segue o ciclo do Capítulo 01. O trecho abaixo é **ilustrativo e resumido**. A aparência exata da tela muda entre versões, e o seu agente pode tomar caminhos um pouco diferentes:

```text
● Lendo data/raw/SP.DYN.LE00.IN.csv (primeiras linhas)…
● Buscando linhas com vírgula dentro de aspas…
  Encontrei nomes como "Korea, Dem. People's Rep.". Vou contar os campos
  a partir do fim da linha: iso3, year e value nunca contêm vírgulas.

● Criar scripts/summary.sh?                       [pedido de permissão]
  > Sim

● Executar: bash scripts/summary.sh data/raw/SP.DYN.LE00.IN.csv
                                                  [pedido de permissão]
  > Sim
  …
  Missing values:     24 (0,4%)

● Repare que a porcentagem saiu com vírgula decimal. Isso vem da
  configuração regional (locale) do sistema. Vou fixar LC_ALL=C no awk
  para que a saída seja igual em qualquer máquina.

● Editar scripts/summary.sh?                      [pedido de permissão]
  > Sim
  …
```

Dois detalhes desse trecho merecem destaque, porque aconteceram de verdade quando este capítulo foi preparado.

O primeiro é a **vírgula dentro dos nomes**. Um script ingênuo que separa as colunas por vírgula quebra em "Korea, Rep.", porque enxerga uma coluna a mais nessas linhas. Avisar no pedido ajudou. Mesmo assim, é o tipo de coisa que você deve conferir no resultado.

O segundo é a **vírgula decimal**. No computador usado para preparar o capítulo, configurado em português do Brasil, a primeira execução do script imprimiu `0,4%` em vez de `0.4%`. Não era um erro de lógica, e sim um efeito da configuração regional (o *locale*), que muda a forma de imprimir números. Um bom agente percebe a inconsistência ao **verificar** a saída e propõe uma correção. Se o seu não perceber, aponte. É um exemplo perfeito de por que a etapa de verificação existe.

### O resultado

Ao final, a saída do script para o arquivo de expectativa de vida deve ser parecida com esta. Esta saída é real: foi obtida ao rodar o script do estado `ch02-end` sobre a cópia fixa dos dados:

```text
$ bash scripts/summary.sh data/raw/SP.DYN.LE00.IN.csv
File:               data/raw/SP.DYN.LE00.IN.csv
Rows:               6384
Entities (ISO3):    261
Rows without ISO3:  120
Years:              2000-2023
Missing values:     24 (0.4%)
```

E, para os outros dois indicadores:

```text
$ bash scripts/summary.sh data/raw/SH.IMM.MEAS.csv
…
Missing values:     619 (9.7%)

$ bash scripts/summary.sh data/raw/SH.MED.PHYS.ZS.csv
…
Missing values:     3399 (53.2%)
```

Os números já contam uma pequena história sobre os dados. A expectativa de vida está quase completa. A vacinação tem algumas lacunas. Já o número de médicos por habitante falta em mais da metade das combinações de país e ano. Isso vai pesar nas análises dos próximos capítulos: qualquer comparação com esse indicador precisa decidir o que fazer com os anos sem dados. E, como vimos no Capítulo 01, essa decisão é sua, não do agente.

As 120 "linhas sem ISO3" também merecem um olhar. Se você perguntar ao agente quais são, ou investigar por conta própria, vai descobrir que correspondem a cinco entidades: quatro grupos de renda (como "High income" e "Low income") e uma categoria "Not classified". Nenhuma delas tem código de três letras no arquivo. São agregados, não países, e voltarão a aparecer no Capítulo 03.

Para encerrar a sessão, digite `/exit`.

## Lendo o que o agente fez

A sessão terminou, mas o trabalho não. Antes de aceitar o resultado, confira o que mudou. Esse hábito, que o Capítulo 07 aprofunda, começa aqui com três comandos do Git:

```bash
git status
```

O `git status` mostra quais arquivos são novos ou foram modificados desde o seu *commit* inicial. Você deve ver `README.md` e `scripts/` como novos, e **nada** em `data/` como modificado. Se algum arquivo de dados aparecer como modificado, pare e investigue: o pedido não autorizava alterar os dados brutos.

```bash
git diff
git diff --stat
```

O `git diff` mostra as alterações linha a linha nos arquivos que o Git já acompanhava. Arquivos novos não aparecem nele enquanto não forem adicionados. Para lê-los, abra-os diretamente:

```bash
cat scripts/summary.sh
```

Leia o script inteiro. Ele é curto o bastante para isso. Você não precisa entender cada detalhe do awk nesta altura do livro, mas consegue responder a algumas perguntas importantes:

- O script faz **só** o que foi pedido? Ou também altera, apaga ou baixa algo?
- Os comentários explicam as decisões menos óbvias, como contar os campos a partir do fim da linha?
- Há mensagens de erro para os casos combinados (sem argumentos, arquivo inexistente)?

Depois, **execute você mesmo**, inclusive nos casos de erro:

```bash
bash scripts/summary.sh
bash scripts/summary.sh arquivo-que-nao-existe.csv
```

O primeiro deve mostrar a mensagem de uso; o segundo, uma mensagem de erro clara. Ambos devem terminar com código de saída diferente de zero. Você pode conferir isso com `echo $?` logo depois de cada comando.

Por fim, uma checagem de sentido, que nenhum teste automático faz por você: escolha um indicador e um país e confira um número na mão.

```bash
grep '"BRA"' data/raw/SP.DYN.LE00.IN.csv | head -3
```

Se o resumo diz que há 24 valores ausentes no arquivo de expectativa de vida, conte-os por outro caminho e veja se o número bate:

```bash
grep -c ',""$' data/raw/SP.DYN.LE00.IN.csv
```

Quando estiver satisfeito, registre o trabalho:

```bash
git add README.md scripts/summary.sh
git commit -m "Add summary script for indicator files"
```

Você acabou de chegar ao estado `ch02-end` do projeto de exemplo. Se o seu script ficou diferente do nosso, não há problema: o que importa é que ele cumpra o pedido e passe nas verificações acima. Se quiser comparar, consulte o estado `ch02-end` no repositório do livro.

> **Dica:** adote desde já a regra "nada de *commit* sem ler o *diff*". Ela parece burocrática numa tarefa de um arquivo, mas é ela que vai salvar você quando o agente alterar quinze arquivos de uma vez.

## Problemas comuns na instalação e como diagnosticá-los

A maior parte dos problemas de instalação se encaixa em poucas categorias. A documentação oficial mantém uma página de solução de problemas organizada pela mensagem de erro. Aqui ficam os casos mais frequentes e o raciocínio para diagnosticá-los.

**"command not found: claude" (ou "'claude' is not recognized").** O programa foi instalado, mas o terminal não o encontra. Em geral, a pasta onde ele foi instalado não está na variável `PATH` (a lista de pastas onde o sistema procura programas). Primeiro, abra um terminal novo, porque o terminal antigo pode não ter carregado a configuração atualizada. Se não resolver, siga a orientação da documentação para incluir a pasta de instalação no `PATH` do seu *shell*.

> **Na prática:** verificado em 2026-11-11 na documentação oficial. O instalador nativo coloca o programa em `~/.local/bin/claude` (macOS e Linux) ou em `%USERPROFILE%\.local\bin\claude.exe` (Windows). No Zsh, a documentação sugere: `echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc`.

**Erros ao baixar o instalador (403, erros de TLS/SSL, "Failed to fetch version").** Quase sempre envolvem a rede: um *proxy* corporativo, um firewall ou certificados desatualizados. Em redes de empresas e universidades, isso é comum. A documentação traz orientações para configurar *proxy* e certificados e sugere instaladores alternativos, como Homebrew ou WinGet.

**Comando de instalação no *shell* errado (Windows).** O PowerShell e o CMD têm sintaxes diferentes, e um comando feito para um falha no outro. Mensagens como "irm is not recognized" indicam que você está no CMD tentando rodar o comando do PowerShell. Confira em qual *shell* você está antes de colar o comando.

**Problemas de login.** Se o navegador não abrir, copie o endereço de login. Se o login falhar, confira se a sua conta inclui acesso ao Claude Code: lembre que, na data da verificação, o plano gratuito não incluía. Para recomeçar, use `/logout` e inicie o programa de novo.

**Comportamento estranho depois de uma atualização.** Rode `claude doctor`. Ele não inicia uma sessão e mostra diagnósticos da instalação e das configurações, o que costuma apontar o problema ou, ao menos, dar a informação certa para buscar na documentação.

> **Dica:** ao pedir ajuda num fórum ou a um colega, inclua a saída de `claude --version` e de `claude doctor` e a mensagem de erro **exata**, copiada, não resumida. Antes de compartilhar, confira se não há dados pessoais, nomes de máquinas internas ou credenciais na saída.

## Exercícios

1. **Escolha a superfície.** Para cada situação, indique a superfície mais adequada (terminal, IDE, desktop ou web) e justifique em uma frase:
   - a) você precisa ajustar um script que roda num servidor acessado por SSH;
   - b) você quer revisar visualmente as alterações propostas num projeto que já está aberto na sua IDE;
   - c) você quer disparar três tarefas independentes num repositório do GitHub e conferir os resultados mais tarde;
   - d) uma colega que nunca usou terminal quer experimentar o agente num projeto pequeno.
2. **Diagnóstico da instalação.** Rode `claude --version` e `claude doctor` e anote as saídas. Identifique na saída do `doctor` pelo menos duas informações que seriam úteis num pedido de ajuda.
3. **Pergunte antes de pedir.** Abra uma sessão na pasta `pipeline-saude` e pergunte quais entidades do arquivo de vacinação **não** são países. Compare a resposta com o arquivo `countries.csv` (dica: a coluna `region` dos agregados é "Aggregates"). O agente acertou? Errou alguma? Como você sabe?
4. **Estenda o script.** Peça ao agente que o `summary.sh` passe a mostrar também o ano com mais valores ausentes. Antes de aprovar as alterações, leia o *diff*. Depois, confira o resultado de outro jeito, com `grep`, `cut`, `sort` e `uniq -c`.
5. **Provoque um erro.** Copie um dos arquivos de dados, remova o cabeçalho e rode o script nessa cópia. O que acontece? O script deveria detectar esse problema? Escreva o pedido que você faria ao agente para tratar esse caso, mas não o execute ainda: voltaremos a pedidos assim no Capítulo 03.

## Resumo

- O Claude Code roda no terminal, em IDEs (VS Code e JetBrains), num aplicativo de desktop e na web. Todas as superfícies usam o mesmo mecanismo; muda a janela pela qual você acompanha o trabalho.
- Terminal, IDE e desktop trabalham nos arquivos do seu computador; a web trabalha numa cópia na nuvem.
- No Windows, use o WSL 2 ou o Git for Windows (com Git Bash) para que os scripts em Bash do livro funcionem como descrito.
- Depois de instalar, confirme com `claude --version` e use `claude doctor` para diagnósticos. O login acontece no primeiro uso, pelo navegador.
- Uma sessão começa na pasta do projeto e alterna entre pedidos, ações do agente, pedidos de permissão e respostas. Comandos de barra, como `/help` e `/exit`, controlam a própria sessão.
- O projeto de exemplo, `pipeline-saude`, usa uma cópia fixa de três indicadores de saúde do Banco Mundial (CC BY 4.0). Ao final do capítulo, ele tem um script `summary.sh` e um README (estado `ch02-end`).
- Antes de registrar o trabalho do agente, confira com `git status`, leia os arquivos, execute você mesmo, inclusive os casos de erro, e cheque ao menos um número na mão.

## Para saber mais

- Documentação oficial, instalação e requisitos: <https://code.claude.com/docs/en/setup> (consultada em 2026-11-11).
- Documentação oficial, guia rápido: <https://code.claude.com/docs/en/quickstart> (consultada em 2026-11-11).
- Documentação oficial, autenticação: <https://code.claude.com/docs/en/authentication> (consultada em 2026-11-11).
- Documentação oficial, solução de problemas de instalação e login: <https://code.claude.com/docs/en/troubleshoot-install> (consultada em 2026-11-11).
- Documentação oficial das superfícies: VS Code (<https://code.claude.com/docs/en/vs-code>), JetBrains (<https://code.claude.com/docs/en/jetbrains>), desktop (<https://code.claude.com/docs/en/desktop-quickstart>) e web (<https://code.claude.com/docs/en/web-quickstart>), consultadas em 2026-11-11.
- Banco Mundial, termos de uso dos conjuntos de dados: <https://www.worldbank.org/ext/en/legal/terms-conditions/datasets> (consultados em 2026-11-11).
- No livro: Capítulo 03 (como escrever bons pedidos), Capítulo 07 (revisão de *diffs*), Capítulo 10 (Git) e Capítulo 11 (permissões e segurança).
