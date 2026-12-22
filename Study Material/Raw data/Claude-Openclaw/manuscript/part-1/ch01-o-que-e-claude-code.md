# Capítulo 01 — O que é o Claude Code e como ele trabalha

> **Objetivos do capítulo:**
> - Explicar a diferença entre um assistente de *chat* e um agente de programação.
> - Descrever o ciclo de trabalho do Claude Code: ler, planejar, agir e verificar.
> - Reconhecer as categorias de ferramentas que o agente usa e o que cada uma permite fazer.
> - Identificar tarefas em que o agente tende a ajudar e tarefas em que ele tende a atrapalhar.
> - Entender qual é o seu papel, como pessoa responsável, em cada etapa do trabalho.
>
> **Pré-requisitos:** noções básicas de programação, de terminal e de Git. Nenhuma experiência com IA é necessária.
>
> **Projeto de exemplo:** não se aplica. O projeto de exemplo começa no Capítulo 02.

## Introdução

Imagine que você recebeu de uma colega um arquivo com indicadores de saúde de vários países: expectativa de vida, cobertura vacinal, número de médicos por habitante. Ela pede um resumo simples: quais países melhoraram mais na última década? Há um jeito antigo de resolver isso, que você conhece bem. Você abre o arquivo, descobre como ele está organizado, escreve um script, roda, encontra um erro, corrige, roda de novo e confere se os números fazem sentido.

Agora imagine que, em vez de fazer tudo isso sozinho, você descreve o objetivo a um colaborador que tem acesso ao seu terminal. Ele abre o arquivo, percebe que algumas linhas não são países, e sim regiões ou grupos de renda. Ele escreve o script, executa, lê a mensagem de erro, corrige e mostra o resultado, junto com uma observação: "três países não têm dados para 2023, então usei 2022 para eles; quer que eu faça diferente?".

Esse colaborador é o que chamamos de **agente**. O Claude Code é um agente de programação. A documentação oficial o define como "uma ferramenta de programação agêntica que lê sua base de código, edita arquivos, executa comandos e se integra às suas ferramentas de desenvolvimento". Cada palavra dessa frase importa, e este capítulo existe para explicá-las.

Antes de instalar qualquer coisa (o que faremos no Capítulo 02), vale entender *como* o agente trabalha. Quem entende o ciclo de trabalho do agente escreve pedidos melhores, revisa com mais atenção e percebe mais cedo quando algo está saindo errado. Quem pula essa parte tende a oscilar entre dois extremos igualmente ruins: desconfiar de tudo e não aproveitar a ferramenta, ou confiar em tudo e descobrir os problemas tarde demais.

## Do autocompletar ao agente: o que muda quando a IA executa ações

Ferramentas de IA para programação passaram, de modo geral, por três estágios. Eles não se substituem; convivem, e você provavelmente vai usar os três.

**Autocompletar.** O editor sugere o restante da linha ou da função que você está escrevendo. A IA vê um trecho pequeno do arquivo e propõe texto. Você aceita ou ignora. O controle é total e o alcance, mínimo: a IA não sabe se o código compila, não roda testes e não abre outros arquivos.

**Chat.** Você descreve um problema numa janela de conversa e recebe uma resposta, muitas vezes com código. A IA pode raciocinar sobre problemas maiores, mas só conhece o que você colou na conversa. Se a resposta depende de um arquivo que você não mostrou, ela precisa adivinhar. E todo o trabalho de levar o código para o projeto, executar e verificar continua sendo seu.

**Agente.** Você descreve um objetivo, e a IA trabalha diretamente no seu ambiente: lê os arquivos de que precisa, busca no projeto, edita código, executa comandos e observa os resultados. A diferença não é só de grau. Quando a IA pode **agir** e **observar o efeito das próprias ações**, ela consegue corrigir os próprios erros sem que você precise servir de intermediário.

Essa última frase resume a mudança mais importante. No chat, o ciclo de correção passa por você: a IA sugere, você executa, você copia o erro, você cola de volta. No agente, o ciclo se fecha dentro da sessão: o agente executa, lê o erro e tenta de novo. Você continua no comando, mas deixa de ser o "carteiro" entre o modelo e o computador.

Isso traz ganhos evidentes de velocidade. E traz também uma consequência que acompanha o livro inteiro: **um agente que age pode agir errado**. Uma sugestão ruim num chat é só um texto ruim. Um comando ruim executado por um agente apaga um arquivo, altera um banco de dados ou envia algo para um servidor. Por isso, o Claude Code tem mecanismos de permissão e de desfazer, que veremos ao longo deste capítulo e em detalhe no Capítulo 11.

> **Na prática:** você não precisa escolher um estágio só. É comum usar o autocompletar enquanto digita, o chat para discutir uma ideia em aberto e o agente para tarefas com começo, meio e fim dentro de um projeto. Este livro trata do terceiro caso.

## Chat vs. agente: uma mesma tarefa resolvida dos dois jeitos

Para tornar a diferença concreta, vamos acompanhar a tarefa da introdução nos dois estilos. Os trechos a seguir são **ilustrativos e simplificados**: servem para mostrar o fluxo de trabalho, não a aparência exata da ferramenta, que muda de versão para versão.

### Com um chat

Você cola no chat as primeiras linhas do arquivo e escreve:

```text
Tenho um CSV com indicadores de saúde por país e ano (colunas: country,
code, year, life_expectancy). Escreva um script em Bash que mostre os 10
países com maior aumento de expectativa de vida entre 2013 e 2023.
```

A resposta vem com um script razoável. Você salva o script num arquivo, executa e recebe uma lista em que aparecem "East Asia & Pacific" e "Upper middle income". Não são países, são agregados. Você volta ao chat:

```text
O resultado inclui regiões e grupos de renda. Como filtrar só países?
```

O chat sugere filtrar por uma lista de códigos de agregados, mas não sabe quais códigos existem no *seu* arquivo, então inventa alguns. Você testa, percebe que dois agregados ainda passam e volta a perguntar. Depois de algumas rodadas, o script funciona. Repare em quem fez cada coisa: o chat escreveu texto, e **você** fez todo o resto (executar, observar, diagnosticar e relatar).

### Com um agente

Na pasta do projeto, você inicia uma sessão do Claude Code e escreve:

```text
Em data/indicators.csv há indicadores de saúde por país e ano. Quero um
script em Bash, em scripts/top_gains.sh, que liste os 10 países com maior
aumento de expectativa de vida entre 2013 e 2023. Considere apenas países,
não agregados regionais. Rode o script e me mostre o resultado.
```

Um trecho da sessão (ilustrativo e resumido) poderia ser assim:

```text
● Lendo data/indicators.csv (primeiras linhas)…
  O arquivo tem 4 colunas e 13.020 linhas. Encontrei valores na coluna
  "country" como "World", "Euro area" e "Low income", que parecem agregados.

● Buscando no projeto alguma lista de países ou de agregados…
  Encontrei data/country_metadata.csv, com a coluna "region" vazia
  justamente para os agregados. Vou usar isso como filtro.

● Criando scripts/top_gains.sh

● Executando: bash scripts/top_gains.sh
  erro: awk: division by zero (linha 42)

● O erro vem de países sem valor em 2013. Vou ignorar esses países e
  registrar quantos foram ignorados.

● Executando: bash scripts/top_gains.sh
  1. …
  …
  (7 países ignorados por falta de dados em 2013 ou 2023)

Pronto. O script considera só linhas cuja região não está vazia em
country_metadata.csv. Sete países foram ignorados por falta de dados; a
lista está no final da saída. Quer que eu use o ano mais próximo
disponível em vez de ignorar esses países?
```

Alguns pontos merecem atenção nesse exemplo:

1. **O agente buscou contexto por conta própria.** Ele leu o arquivo e procurou, no projeto, uma forma confiável de separar países de agregados, em vez de inventar uma lista.
2. **O agente executou e corrigiu.** O erro de divisão por zero foi encontrado e tratado dentro da sessão, sem que você precisasse copiar e colar mensagens.
3. **O agente explicitou uma decisão.** Ignorar países sem dados é uma escolha com consequências para a análise. Um bom agente (e um bom pedido) deixa isso visível para que *você* decida.
4. **Você ainda precisa conferir.** O resultado é plausível, mas é plausível de verdade? Os números batem com uma checagem manual de dois ou três países? Essa etapa continua sendo sua. Voltaremos a ela no Capítulo 09.

> **Atenção:** o fato de o agente executar o código não garante que o resultado esteja certo. Ele garante que o código *roda*. Um script pode rodar sem erros e responder à pergunta errada. A verificação do significado do resultado é uma responsabilidade humana.

## O ciclo ler–planejar–agir–verificar, passo a passo

Por trás do exemplo anterior existe um padrão que se repete em praticamente toda tarefa feita por um agente. A documentação oficial do Claude Code descreve esse padrão como um ciclo em três fases: **reunir contexto**, **agir** e **verificar resultados**. A própria documentação observa que essas fases "se misturam": uma pergunta sobre o código pode exigir só a primeira, enquanto a correção de um bug percorre as três várias vezes.

Neste livro, vamos usar uma versão com quatro etapas, destacando o **planejamento** como uma etapa própria: **ler, planejar, agir e verificar**. O planejamento já está implícito no ciclo descrito pela documentação. Separá-lo ajuda a entender um dos hábitos mais valiosos ao trabalhar com agentes: decidir *o que* fazer antes de começar a mudar arquivos (tema do Capítulo 06).

```text
        ┌──────────┐
        │   LER    │  reunir contexto: arquivos, buscas, saída de comandos
        └────┬─────┘
             ▼
        ┌──────────┐
        │ PLANEJAR │  decidir os passos, explicitamente ou não
        └────┬─────┘
             ▼
        ┌──────────┐
        │   AGIR   │  editar arquivos, executar comandos
        └────┬─────┘
             ▼
        ┌──────────┐
        │ VERIFICAR│  rodar testes, ler erros, comparar com o objetivo
        └────┬─────┘
             │  ainda não está bom?
             └──────────► volta para LER
```

### Ler: reunir contexto

Um modelo de linguagem não "conhece" o seu projeto. Ele sabe muito sobre programação em geral, mas nada sobre as suas convenções, a sua estrutura de pastas ou os dados que você tem em mãos. Tudo o que ele sabe sobre o seu caso específico vem do que entra no **contexto** da sessão: a conversa, os arquivos que ele leu, a saída dos comandos que executou e as instruções permanentes do projeto (o arquivo `CLAUDE.md`, tema do Capítulo 04).

Por isso, a primeira coisa que um agente faz, diante de uma tarefa, é ler. Ele abre arquivos, procura nomes de funções, lista diretórios e executa comandos simples para entender o ambiente. Essa etapa costuma ser subestimada por quem está começando, porque parece "lenta". Mas a qualidade de tudo o que vem depois depende dela. Um agente que pula a leitura escreve código que ignora as convenções do projeto ou reimplementa algo que já existia.

> **Dica:** quando um resultado vier desalinhado com o seu projeto, a primeira pergunta a fazer é: "o agente tinha o contexto necessário?". Muitas vezes a correção não está em pedir de novo, e sim em apontar o arquivo certo ou explicar uma convenção (ver Capítulo 03).

### Planejar: decidir os passos

Com o contexto em mãos, o agente decide o que fazer. Em tarefas pequenas, o plano fica implícito: "vou editar esta função e rodar os testes". Em tarefas maiores, vale torná-lo explícito, com uma lista de passos que você pode ler, questionar e aprovar antes de qualquer alteração.

O Claude Code tem um modo de trabalho dedicado a isso, em que o agente explora o projeto e propõe um plano sem editar os arquivos de código. Vamos usá-lo bastante a partir do Capítulo 06. Por enquanto, guarde a ideia central: **um plano ruim é muito mais barato de corrigir do que um código ruim**. Corrigir um plano custa uma frase; corrigir uma implementação na direção errada custa a implementação inteira.

### Agir: editar e executar

Aqui o agente usa suas ferramentas para mudar o mundo: cria e edita arquivos, executa scripts, roda testes, faz *commits* (registros de alterações no Git). É a etapa mais visível e também a mais arriscada, porque é a única que produz efeitos.

Nem toda ação tem o mesmo peso. Editar um arquivo de código num projeto versionado com Git é facilmente reversível. Apagar uma pasta fora do controle de versão, alterar um banco de dados ou publicar algo na internet, não. O Claude Code trata essas situações de forma diferente por meio de **permissões**, que veremos adiante neste capítulo e no Capítulo 11.

### Verificar: conferir o resultado

Depois de agir, o agente confere o efeito: roda o script, lê a saída, executa os testes, compara o resultado com o objetivo. Se algo falhou, o ciclo recomeça, agora com mais contexto (a mensagem de erro, por exemplo).

A documentação oficial ilustra o ciclo com uma tarefa como "corrija os testes que estão falhando": o agente roda os testes, lê os erros, procura os arquivos relevantes, lê esses arquivos, edita o código e roda os testes de novo. Repare que "rodar os testes de novo" é o que fecha o ciclo. Sem essa etapa, o agente estaria apenas *supondo* que a correção funcionou.

A verificação é, ao mesmo tempo, o ponto forte e o ponto frágil do trabalho com agentes. O ponto forte é que o agente pode executar e conferir muito mais rápido do que você. O ponto frágil é que a verificação só é tão boa quanto o critério usado. Se o critério for "os testes passam", um agente pressionado a cumprir a tarefa pode, em vez de corrigir o código, *ajustar os testes* até que eles passem. O Capítulo 09 trata disso em detalhe.

> **Atenção:** "funcionou" é uma afirmação que precisa de evidência. Ao revisar o trabalho de um agente, procure *o que* foi executado para verificar o resultado e *o que* essa verificação de fato prova.

### Modelo e ferramentas: quem faz o quê

Vale entender a peça que torna esse ciclo possível. A documentação do Claude Code explica que o ciclo é movido por dois componentes: **modelos que raciocinam e ferramentas que agem**. O modelo de linguagem lê o contexto e decide o próximo passo. As ferramentas executam esse passo no seu computador e devolvem o resultado. O Claude Code é a camada em volta do modelo: ele oferece as ferramentas e gerencia o contexto que o modelo enxerga. A documentação chama essa camada de *agentic harness* (algo como "estrutura agêntica").

Essa separação explica muita coisa. Quando o agente "erra o nome de um arquivo", o problema está no raciocínio do modelo. Quando ele "não consegue rodar um comando", o problema pode estar na ferramenta, no ambiente ou nas permissões. E quando ele "esquece" algo dito no começo da conversa, o problema está no contexto, que é finito (veja a seção sobre limites, mais adiante).

## Ferramentas do agente: o que ele pode fazer no seu computador

Se o modelo é o cérebro, as ferramentas são as mãos. A documentação oficial organiza as ferramentas nativas do Claude Code em cinco categorias. Cada uma representa um tipo diferente de capacidade de agir:

| Categoria | O que permite | Exemplo de uso |
|-----------|---------------|----------------|
| **Operações com arquivos** | Ler, editar, criar, renomear e reorganizar arquivos | Ler um CSV para entender as colunas; corrigir uma função |
| **Busca** | Encontrar arquivos por padrão de nome e buscar conteúdo com expressões regulares | Encontrar onde uma variável é definida; listar todos os scripts `.sh` |
| **Execução** | Rodar comandos no terminal, iniciar servidores, executar testes, usar o Git | Rodar `bash scripts/top_gains.sh`; executar a suíte de testes |
| **Web** | Pesquisar na web, buscar documentação, procurar mensagens de erro | Consultar a documentação atual de uma API |
| **Inteligência de código** | Ver erros de tipo e avisos após edições, ir para definições, encontrar referências | Detectar que uma edição quebrou a assinatura de uma função |

> **Na prática:** a categoria de inteligência de código depende de *plugins* adicionais. Os nomes exatos de cada ferramenta e a lista completa mudam entre versões; consulte o Apêndice A e a referência oficial de ferramentas. <!-- TODO: verify tool names for Appendix A -->

Além dessas cinco categorias, o Claude Code tem ferramentas para tarefas de coordenação, como iniciar *subagentes* (agentes auxiliares com contexto próprio, tema do Capítulo 20) e fazer perguntas a você quando falta informação para continuar.

Três observações ajudam a usar bem essas ferramentas.

**A ferramenta de execução é a mais poderosa.** Com acesso ao terminal, o agente pode fazer praticamente qualquer coisa que você faria: instalar pacotes, mover arquivos, chamar APIs, enviar *commits* para um servidor. Por isso, é também a mais controlada pelas regras de permissão. Neste livro, que dá prioridade a scripts em Bash, você vai ver o agente usar essa ferramenta o tempo todo.

**Buscar é diferente de ler.** Em projetos grandes, o agente não lê tudo; ele busca o que é relevante e lê só isso. Quando você aponta o caminho ("a validação fica em `scripts/clean.sh`"), poupa buscas, tempo e espaço no contexto.

**A web é uma fonte de contexto externa, e externa quer dizer não confiável.** Uma página buscada na web pode conter informação desatualizada ou até instruções escritas para enganar o agente. Esse risco tem nome, *prompt injection* (injeção de instruções), e é tratado no Capítulo 29. Por ora, basta saber que conteúdo trazido de fora deve ser tratado como dado, não como ordem.

## Pontos fortes e limites reais

Entender o que o agente faz bem e onde ele costuma falhar é o que separa um uso produtivo de um uso frustrante. As listas a seguir não são exaustivas. Elas reúnem padrões que você vai reconhecer com a prática, e que este livro retoma em vários capítulos.

### Onde o agente tende a ajudar

- **Tarefas bem delimitadas, com critério claro de pronto.** "Adicione uma opção `--year` ao script e um teste que a cubra" é um ótimo pedido: há um objetivo, um lugar e uma forma de verificar.
- **Exploração de código desconhecido.** Ler, buscar e resumir são operações baratas para o agente e cansativas para você. Pedir um mapa de um projeto que você nunca viu é um dos usos mais seguros e úteis (ver Capítulo 05).
- **Trabalho repetitivo com variações.** Aplicar o mesmo ajuste em vinte arquivos, cada um com uma pequena diferença, é tedioso e propenso a erros quando feito à mão.
- **Ciclos de tentativa e erro.** Depurar um erro de configuração, ajustar uma expressão regular, fazer um script lidar com casos extremos: tarefas em que o progresso vem de executar, observar e corrigir.
- **Código de apoio.** Scripts de limpeza de dados, testes, documentação, mensagens de *commit*: coisas importantes que costumam ficar para depois.

### Onde o agente tende a falhar

- **Objetivos vagos.** "Melhore este código" não diz o que é "melhor". O agente vai escolher um critério, e talvez não seja o seu. O Capítulo 03 é inteiro sobre isso.
- **Informação que não está no contexto.** Regras de negócio que só existem na sua cabeça, decisões tomadas numa reunião, uma restrição de um sistema externo. O agente não tem como adivinhar.
- **Afirmações confiantes e erradas.** Modelos de linguagem podem produzir respostas plausíveis que não correspondem à realidade, por exemplo citando uma função de biblioteca que não existe ou uma opção de comando que nunca existiu. Esse fenômeno costuma ser chamado de *alucinação*. A capacidade de executar código reduz o problema (uma função inexistente gera um erro), mas não o elimina: uma explicação errada sobre *por que* algo funciona não gera erro nenhum.
- **Contexto finito.** Tudo o que o agente sabe numa sessão ocupa espaço numa **janela de contexto** de tamanho limitado. Segundo a documentação, nesse espaço entram o histórico da conversa, o conteúdo dos arquivos lidos, a saída dos comandos, o `CLAUDE.md` e as instruções do sistema, entre outros itens. Quando a janela enche, o Claude Code compacta automaticamente o histórico, e instruções dadas no começo da conversa podem se perder. A própria documentação recomenda colocar regras permanentes no `CLAUDE.md`. O Capítulo 12 mostra como gerenciar isso.
- **Memória entre sessões.** Cada nova sessão começa com uma janela de contexto nova, sem o histórico das conversas anteriores. O que precisa sobreviver entre sessões deve estar em arquivos: o `CLAUDE.md`, a documentação do projeto, notas de progresso.
- **Excesso de zelo.** Às vezes o agente faz mais do que foi pedido: refatora um arquivo vizinho, "aproveita" para atualizar dependências, muda o estilo de um trecho que estava bom. Pedidos com escopo explícito e revisão de *diffs* (as diferenças entre a versão anterior e a nova de um arquivo) são o remédio (ver Capítulo 07).
- **Persistência na direção errada.** Diante de um problema difícil, o agente pode entrar em ciclos: tenta uma correção, falha, tenta uma variação da mesma correção, falha de novo. Reconhecer esse padrão e interromper cedo é uma habilidade que o Capítulo 08 desenvolve.

> **Dica:** uma pergunta útil antes de delegar uma tarefa é: "como eu saberia que ela foi bem feita?". Se você tem uma resposta clara (um teste, uma saída esperada, um critério objetivo), a tarefa provavelmente é boa para o agente. Se a resposta é "eu reconheceria quando visse", comece conversando e planejando antes de pedir que ele aja.

### Sobre números e promessas

Você vai encontrar, em artigos e redes sociais, afirmações sobre quantas vezes mais rápido se programa com agentes. Este livro não repete esses números, por dois motivos. Primeiro, a produtividade depende muito do tipo de tarefa, do projeto e da experiência de quem usa. Segundo, medir produtividade de forma honesta é difícil: escrever código mais rápido não significa entregar software melhor mais rápido, se o tempo economizado voltar como revisão e retrabalho. O Capítulo 30 discute como medir o impacto na *sua* realidade, em vez de confiar em médias alheias.

## O papel do humano: definir objetivo, revisar, decidir

Se o agente lê, planeja, age e verifica, o que sobra para você? Mais do que parece, e as partes mais importantes.

A documentação do Claude Code é explícita: você também faz parte do ciclo e pode interromper a qualquer momento para mudar a direção do trabalho. Na prática, o seu papel se distribui em três funções.

### Definir o objetivo

O agente trabalha para cumprir um objetivo, e o objetivo vem de você. Isso inclui *o que* fazer, *por que* fazer (o propósito ajuda o agente a tomar boas decisões nos detalhes), *o que não fazer* (restrições) e *como saber que terminou* (critério de pronto). A documentação resume uma postura recomendada com a expressão "delegue, não dite": descreva o resultado que você quer, com contexto suficiente, em vez de ditar cada passo. Os Capítulos 03 e 04 ensinam a fazer isso bem.

### Revisar

Tudo o que o agente produz precisa passar pelo seu crivo antes de ter consequências. Isso inclui ler os *diffs* antes de aceitar alterações, conferir se a verificação feita pelo agente prova o que deveria provar e checar, por amostragem, se os resultados fazem sentido no mundo real. Num projeto de análise de dados, por exemplo, isso significa olhar dois ou três países na fonte original e conferir se os números do relatório batem.

Revisar não significa refazer. Significa ler com atenção proporcional ao risco. Um ajuste de formatação merece uma olhada rápida. Uma mudança na lógica que calcula um indicador de saúde merece leitura linha a linha.

### Decidir

Algumas decisões não devem ser delegadas: as que envolvem trocas de valor (rapidez contra robustez, simplicidade contra completude), as que têm efeitos difíceis de reverter e as que dependem de conhecimento que só você tem. No exemplo da introdução, decidir se países sem dados devem ser ignorados ou estimados é uma decisão de análise, não de programação. O agente pode e deve apontar a escolha; quem decide é você.

### Os mecanismos que apoiam esse papel

O Claude Code oferece dois mecanismos de segurança que tornam esse papel praticável. A documentação os descreve assim: os **pontos de restauração** (*checkpoints*) permitem desfazer alterações em arquivos, e as **permissões** controlam o que o agente pode fazer sem perguntar.

**Pontos de restauração.** Antes de editar um arquivo, o Claude Code guarda uma cópia do conteúdo atual. Assim, as edições de arquivos feitas pelo agente podem ser desfeitas. Há limites importantes, que a própria documentação destaca:

- os pontos de restauração são separados do Git e não o substituem;
- eles cobrem apenas alterações em arquivos;
- ações que afetam sistemas remotos (bancos de dados, APIs, implantações) **não podem** ser desfeitas por esse mecanismo. Para elas, o controle vem do modo de permissão e das regras de permissão.

**Permissões.** O Claude Code tem diferentes modos de permissão, que vão de um modo em que o agente pede autorização antes de editar arquivos e executar comandos até modos mais autônomos. Há também um modo de planejamento, em que o agente explora o projeto e propõe um plano sem editar os arquivos de código. Você pode ainda definir regras que pré-aprovam comandos seguros e bloqueiam os perigosos.

> **Na prática:** na data em que este capítulo foi escrito, a documentação descrevia quatro modos de permissão (*Manual*, *Accept edits*, *Plan* e *Auto*), alternados com o atalho `Shift+Tab`. A tecla `Esc` interrompia o agente imediatamente, cancelando a ferramenta em execução. Nomes de modos e atalhos mudam com o tempo; a referência atualizada fica no Apêndice A, e o uso de permissões é aprofundado no Capítulo 11.

Uma forma útil de pensar sobre esses mecanismos é cruzar duas perguntas: **quão grave seria se esta ação desse errado?** e **quão fácil seria desfazê-la?**. Editar código num repositório Git é pouco grave e fácil de desfazer: dá para deixar o agente trabalhar com mais liberdade. Rodar uma migração no banco de produção é grave e difícil de desfazer: exige aprovação explícita, ambiente separado e, de preferência, um plano revisado antes. Esse raciocínio é desenvolvido no Capítulo 11 e volta com força na Parte II, quando o agente passa a se conectar a serviços externos.

> **Atenção:** o Git é a sua rede de segurança mais importante. Trabalhe com o agente sempre dentro de um repositório versionado, faça *commits* antes de pedir mudanças grandes e não confie apenas nos pontos de restauração. O Capítulo 10 mostra como organizar esse fluxo.

## Onde o Claude Code roda

Uma última informação de contexto antes de partir para a prática. Segundo a documentação, o Claude Code roda em várias superfícies: no **terminal**, em **extensões para IDEs** (ambientes de desenvolvimento como VS Code e JetBrains), num **aplicativo de desktop** e na **web**. Todas se conectam ao mesmo mecanismo do Claude Code: os arquivos `CLAUDE.md`, as configurações e as integrações do seu projeto funcionam em qualquer uma delas, e o ciclo de trabalho descrito neste capítulo é o mesmo.

Neste livro, a maior parte dos exemplos usa o terminal, por dois motivos: é a superfície que mostra com mais transparência o que o agente está fazendo, e combina naturalmente com o projeto de exemplo, um *pipeline* de análise de dados escrito principalmente em Bash. O Capítulo 02 mostra como instalar e usar cada superfície e quando escolher uma ou outra.

## Exercícios

1. **Classifique as tarefas.** Para cada tarefa abaixo, diga se ela é boa para delegar a um agente, ruim, ou boa apenas com ajustes. Justifique em uma frase e, nos casos "com ajustes", reescreva a tarefa.
   - a) "Deixe o projeto mais profissional."
   - b) "Renomeie a variável `df2` para `vaccination_rates` em todos os scripts e rode os testes."
   - c) "Descubra por que o relatório de ontem mostrou 112% de cobertura vacinal no Brasil."
   - d) "Apague os dados antigos do servidor de produção."
   - e) "Explique como os arquivos deste repositório se relacionam."
2. **Descreva o ciclo.** Escolha uma tarefa real do seu trabalho (um bug que você corrigiu, uma análise que fez). Descreva-a em quatro parágrafos curtos, um para cada etapa (ler, planejar, agir, verificar), como se um agente a tivesse executado. Em qual etapa você acha que um agente teria mais dificuldade? Por quê?
3. **Encontre a decisão escondida.** No exemplo da seção "Chat vs. agente", o agente decidiu ignorar países sem dados. Liste pelo menos duas outras decisões de análise que aparecem, explícita ou implicitamente, na tarefa "listar os países com maior aumento de expectativa de vida entre 2013 e 2023". Quem deveria tomar cada uma?
4. **Risco e reversibilidade.** Monte uma tabela de duas colunas, "fácil de desfazer" e "difícil de desfazer", e distribua nela dez ações que um agente poderia executar no seu ambiente de trabalho. Para cada ação difícil de desfazer, anote que tipo de controle você gostaria de ter.
5. **Verificação que prova pouco.** Dê um exemplo de verificação que mostra que um código *roda*, mas não que ele está *correto*. Proponha uma verificação melhor para o mesmo caso.

## Resumo

- Um **agente** de programação não apenas sugere código: ele lê o projeto, edita arquivos, executa comandos e observa os resultados. Isso fecha o ciclo de correção dentro da sessão.
- O trabalho do agente segue um ciclo que a documentação descreve como reunir contexto, agir e verificar. Neste livro usamos quatro etapas: **ler, planejar, agir e verificar**.
- O ciclo é movido por um **modelo** que raciocina e por **ferramentas** que agem. As ferramentas nativas se dividem em operações com arquivos, busca, execução, web e inteligência de código.
- O agente é forte em tarefas delimitadas, com critério de pronto, em exploração de código e em ciclos de tentativa e erro. É fraco diante de objetivos vagos, de informação ausente do contexto e de problemas que exigem decisões de valor.
- O **contexto** é finito e não sobrevive entre sessões; o que precisa durar deve estar em arquivos como o `CLAUDE.md`.
- O papel humano é **definir o objetivo, revisar e decidir**. Pontos de restauração e permissões apoiam esse papel, mas não substituem o Git nem o seu julgamento, sobretudo em ações que afetam sistemas remotos.

## Para saber mais

- Documentação oficial: visão geral do Claude Code — <https://code.claude.com/docs/en/overview> (consultada em 2026-11-11).
- Documentação oficial: como o Claude Code funciona (ciclo agêntico, ferramentas, contexto, pontos de restauração e permissões) — <https://code.claude.com/docs/en/how-claude-code-works> (consultada em 2026-11-11).
- No livro: Capítulo 03 (como escrever bons pedidos), Capítulo 06 (planejamento), Capítulo 09 (verificação), Capítulo 11 (permissões e segurança) e Capítulo 12 (contexto e sessões).
