# Esboço do livro — proposta para aprovação

> Status: **aprovado pelo autor em 2026-11-11**, adaptado à fonte do Banco Mundial.
> Nomes de comandos, flags e recursos citados aqui são referências de planejamento; cada um será verificado na documentação oficial antes de entrar no manuscrito (ver `notes/verification-log.md`).
> Projeto de exemplo: **pipeline de análise de dados** (decidido em 2026-11-11). Evolução proposta na seção abaixo.

## Evolução do projeto de exemplo (proposta)

Linguagens (preferência do autor, 2026-11-11): **Bash sempre que possível**, depois **Python** quando o Bash não for adequado, e **R** só se necessário (ex.: estatística ou gráficos específicos). Premissas a aprovar: dependências mínimas, dados públicos com licença aberta e **sem dados pessoais**. Nome provisório do projeto: `pipeline-exemplo`.

| Tag | O que o pipeline ganha |
|-----|------------------------|
| `ch02-end` | Esqueleto: estrutura de pastas e script Bash que lê um CSV e imprime um resumo (coreutils/awk) |
| `ch03-end` | Limpeza básica (tipos, valores ausentes) a partir de pedidos bem estruturados |
| `ch04-end` | `CLAUDE.md` do projeto (convenções, comandos de execução, layout de dados) |
| `ch05-end` | `ARCHITECTURE.md` gerado e revisado; mapeamento do fluxo ingestão → limpeza → análise |
| `ch06-end` | Plano aprovado para a etapa de agregação e relatório |
| `ch07-end` | Etapas `ingest`, `clean` (Bash), `analyze` (Python onde o Bash não basta), `report`; orquestração por script Bash ou Makefile; refatoração do script inicial |
| `ch08-end` | Três bugs plantados e corrigidos (encoding, fuso/data, agregação com nulos) |
| `ch09-end` | Testes com dados de amostra: Bats para as etapas em Bash, pytest para as partes em Python; TDD de uma métrica nova |
| `ch10-end` | Histórico de commits organizado, branch por funcionalidade, conflito resolvido |
| `ch11-end` | Configuração de permissões do projeto; credenciais fora do repositório |
| `ch12-end` | Tarefa longa (novo relatório) conduzida em várias sessões com arquivo de progresso |
| `ch13-end` | Comando personalizado de revisão, hook de formatação/lint, skill de análise |
| `ch14-end` | v1.0: README, script de execução em Bash, relatório em Markdown/HTML, CI básica, repositório publicado |
| `ch15-end` | Documento de arquitetura do sistema-alvo (Parte II) |
| `ch16-end` | Servidor MCP pronto conectado (ex.: banco local ou sistema de arquivos) |
| `ch17-end` | Servidor MCP próprio (Python) expondo consultas ao pipeline |
| `ch18-end` | Dados migrados para um banco (ex.: SQLite → PostgreSQL), migrações versionadas |
| `ch19-end` | Ingestão a partir de uma API pública; teste de interface do relatório |
| `ch20-end` | Subagentes revisor e testador do projeto |
| `ch21-end` | Três melhorias desenvolvidas em paralelo com worktrees |
| `ch23-end` | Execução headless agendável gerando relatório estruturado |
| `ch24-end` | GitHub Actions: testes, revisão de PR assistida |
| `ch25-end` | Dockerfile, docker compose, IaC mínima para deploy |
| `ch26-end` | Agente próprio (Agent SDK, Python) para análise exploratória, com avaliação |
| `ch27-end` | Rotina recorrente de atualização dos dados com notificação |
| `ch31-end` | Sistema completo integrado |

**Fonte de dados:** Banco Mundial, indicadores de saúde dos World Development Indicators (decisão do autor, 2026-11-11). Detalhes de licença em `notes/data-sources.md`. Na Parte I, o projeto usa um recorte fixo versionado no repositório, só com indicadores verificados como CC BY 4.0: expectativa de vida (SP.DYN.LE00.IN), vacinação contra sarampo (SH.IMM.MEAS) e médicos por 1.000 habitantes (SH.MED.PHYS.ZS). A partir do Capítulo 19, a ingestão é feita pela API do Banco Mundial.

Adaptações ao Banco Mundial (a confirmar com os dados reais ao preparar cada capítulo):
- **Cap. 03/07:** separar países de agregados (regiões, grupos de renda, "World") que aparecem misturados nos dados.
- **Cap. 08:** bugs plausíveis com esses dados, todos observados na cópia de 2026-11-11: nomes com vírgula ("Korea, Rep.") quebrando a separação por vírgula; *locale* pt-BR trocando o separador decimal na saída do awk; grupos de renda sem código ISO3; nomes de região com espaço no final ("Latin America & Caribbean "); valores ausentes (53% em médicos por 1.000 habitantes); agregados contados como países.
- **Extração:** o download em CSV compactado (`downloadformat=csv`) deu timeout em 2026-11-11; a cópia foi feita pela API JSON e convertida com `jq` (ver `example-project/data/ATTRIBUTION.md`).
- **Cap. 09:** testes com um pequeno recorte de países e anos.
- **Cap. 14:** o relatório v1.0 compara indicadores por região e ao longo do tempo e inclui a atribuição exigida pela licença.
- **Cap. 17:** o servidor MCP expõe consultas do tipo "indicador X para o país Y no período Z".
- **Cap. 18:** modelo relacional com países, indicadores e observações.
- **Cap. 19:** ingestão pela API (JSON), limites de taxa e respostas vazias ou intermitentes (observadas na verificação de 2026-11-11).
- **Cap. 26/27:** agente de análise exploratória e rotina periódica de atualização dos dados.

---

## Front matter (`manuscript/00-front-matter/`)

- **Prefácio** — por que este livro, para quem é, o que ele não é.
- **Como ler este livro** — Parte I vs. Parte II; trilhas sugeridas (desenvolvedor, pesquisador, líder técnico); convenções tipográficas e caixas; como usar as tags do projeto de exemplo; política de versões (conceitos no corpo, detalhes voláteis nos apêndices).

---

# Parte I — Claude Code em projetos

## Bloco A — Fundamentos

### Capítulo 01 — O que é o Claude Code e como ele trabalha
Projeto de exemplo: não se aplica.
1. Do autocompletar ao agente: o que muda quando a IA executa ações
2. Chat vs. agente: uma mesma tarefa resolvida dos dois jeitos (exemplo lado a lado)
3. O ciclo ler–planejar–agir–verificar, passo a passo
4. Ferramentas do agente: ler arquivos, editar, executar comandos, buscar
5. Pontos fortes e limites reais (alucinação, contexto finito, excesso de confiança)
6. O papel do humano: definir objetivo, revisar, decidir
- Exercícios: classificar tarefas como "boa para agente" / "ruim para agente"; descrever o ciclo em uma tarefa do próprio trabalho.

### Capítulo 02 — Instalação, ambientes e primeira sessão
Projeto de exemplo: — → `ch02-end` (criação do projeto).
1. Onde o Claude Code roda: terminal, IDE, web e desktop (quando usar cada um)
2. Instalação e autenticação (detalhes de versão em apêndice)
3. Anatomia de uma sessão: entrada, saída, ferramentas, pedidos de permissão
4. Primeira sessão guiada: criando o esqueleto do projeto de exemplo
5. Lendo o que o agente fez: arquivos criados, comandos executados
6. Problemas comuns na instalação e como diagnosticá-los
- Exercícios: reproduzir a sessão guiada; pedir ao agente que explique o que fez.

### Capítulo 03 — A arte de pedir: escrevendo boas instruções
Projeto de exemplo: `ch02-end` → `ch03-end`.
1. Por que o pedido importa mais para um agente do que para um chat
2. Os quatro ingredientes: objetivo, contexto, restrições, critério de pronto
3. Pedidos vagos vs. precisos: cinco pares comentados
4. Exemplos como especificação (entradas/saídas esperadas, arquivos de referência)
5. Iterando sobre o resultado: corrigir, refinar, recomeçar
6. Antipadrões: pedir demais de uma vez, instruções contraditórias, "faça funcionar"
- Exercícios: reescrever pedidos ruins; adicionar uma funcionalidade pequena ao projeto com um pedido estruturado.

### Capítulo 04 — Memória do projeto: o CLAUDE.md
Projeto de exemplo: `ch03-end` → `ch04-end`.
1. O problema da amnésia entre sessões
2. O que colocar (e o que não colocar) num CLAUDE.md
3. Hierarquia de memória: global, projeto, subpasta
4. Escrevendo o CLAUDE.md do projeto de exemplo, seção por seção
5. Mantendo a memória viva: quando e como atualizar
6. Sinais de um CLAUDE.md ruim (longo demais, desatualizado, genérico)
- Exercícios: auditar um CLAUDE.md problemático; criar um para um projeto pessoal.

## Bloco B — O ciclo de desenvolvimento

### Capítulo 05 — Explorando e entendendo uma base de código
Projeto de exemplo: `ch04-end` → `ch05-end` (+ um repositório open source de apoio, a escolher).
1. Primeiro contato: perguntas de mapeamento que funcionam
2. Mapeando a arquitetura: módulos, dependências, pontos de entrada
3. Rastreando um fluxo de ponta a ponta
4. Verificando as respostas do agente contra o código
5. Gerando documentação de onboarding (e revisando-a)
- Exercícios: mapear um projeto desconhecido; produzir um ARCHITECTURE.md e conferi-lo.

### Capítulo 06 — Planejar antes de codar
Projeto de exemplo: `ch05-end` → `ch06-end`.
1. Por que planejar com um agente economiza tempo e evita retrabalho
2. Plan mode: explorar sem alterar
3. Decompondo tarefas e listas de afazeres
4. Lendo um plano criticamente: o que aprovar, o que corrigir
5. Planos como artefato: salvar, versionar, retomar
- Exercícios: planejar uma funcionalidade média; corrigir um plano com falhas propositais.

### Capítulo 07 — Escrevendo, editando e refatorando código
Projeto de exemplo: `ch06-end` → `ch07-end`.
1. Mudanças pequenas e incrementais como regra
2. Revisando diffs: o que procurar
3. Implementando a funcionalidade planejada no capítulo 06
4. Refatoração segura: testes antes, mudança de comportamento zero
5. Quando desfazer e recomeçar
6. Estilo e convenções: fazendo o agente seguir o padrão do projeto
- Exercícios: refatorar um módulo com testes como rede de proteção; revisar um diff com problemas escondidos.

### Capítulo 08 — Depuração com o Claude Code
Projeto de exemplo: `ch07-end` → `ch08-end` (bugs plantados).
1. Entregando o problema certo: logs, stack traces, passos para reproduzir
2. Reprodução primeiro: transformar o bug em teste que falha
3. Hipóteses e experimentos: depuração como método científico
4. Causa raiz vs. sintoma: desconfiando de correções rápidas
5. Quando o agente entra em loop: como interromper e redirecionar
- Exercícios: três bugs plantados no projeto, em ordem crescente de dificuldade.

### Capítulo 09 — Testes e verificação
Projeto de exemplo: `ch08-end` → `ch09-end`.
1. "Sempre rode o código": verificação como parte do ciclo
2. TDD com o agente: teste primeiro, implementação depois
3. Gerando testes úteis (e não só cobertura)
4. Testes ajustados para passar: como detectar e evitar
5. Outras formas de verificação: lint, tipos, execução manual, revisão
- Exercícios: identificar testes "viciados"; escrever com o agente a suíte de um módulo via TDD.

### Capítulo 10 — Git e versionamento
Projeto de exemplo: `ch09-end` → `ch10-end`.
1. Git como rede de segurança para trabalhar com agentes
2. Commits: granularidade e mensagens
3. Branches por tarefa
4. Resolvendo conflitos com ajuda do agente
5. Pull requests e revisão de código (local; integração com GitHub no Capítulo 24)
- Exercícios: criar uma branch, gerar commits atômicos, resolver um conflito preparado.

## Bloco C — Controle e produtividade

### Capítulo 11 — Permissões, segurança e boas práticas
Projeto de exemplo: `ch10-end` → `ch11-end`.
1. O modelo de permissões e por que ele existe
2. Modos de permissão: do mais restrito ao mais autônomo
3. Comandos perigosos e listas de permitir/negar
4. Segredos e `.env`: mantendo credenciais fora do contexto
5. Calibrando confiança: matriz risco × reversibilidade
- Exercícios: configurar permissões do projeto de exemplo; analisar cenários de risco.

### Capítulo 12 — Gerenciando contexto, sessões e custo
Projeto de exemplo: `ch11-end` → `ch12-end`.
1. A janela de contexto: o que ocupa espaço e por que isso importa
2. Limpar vs. compactar: quando usar cada um
3. Retomando sessões
4. Tarefas longas: dividir, registrar progresso, recomeçar limpo
5. Custo: de onde vem e como acompanhar
- Exercícios: conduzir uma tarefa longa em várias sessões com um arquivo de progresso.

### Capítulo 13 — Personalizando o Claude Code
Projeto de exemplo: `ch12-end` → `ch13-end`.
1. Arquivos de configuração e seus níveis
2. Comandos de barra personalizados
3. Hooks: automatizando ações antes e depois de ferramentas
4. Skills: empacotando conhecimento e fluxos
5. Quando personalizar e quando não (custo de manutenção)
- Exercícios: criar um comando de revisão, um hook de formatação e uma skill para o projeto.

### Capítulo 14 — Projeto guiado do início ao fim
Projeto de exemplo: `ch13-end` → `ch14-end` (versão publicada).
1. Revisitando o projeto: o que temos e o que falta
2. Planejamento da versão 1.0
3. Implementação em ciclos curtos (aplicando os capítulos 03–13)
4. README, documentação e licença
5. Testes completos e CI básica (detalhada no Capítulo 24)
6. Publicação do repositório
7. Retrospectiva: o que o agente fez bem, onde precisou de correção
- Exercícios: repetir o processo com um projeto próprio, com checklist.

---

# Parte II — Claude Code e outros serviços em projetos complexos

## Bloco D — Conectando o Claude Code ao mundo

### Capítulo 15 — Arquitetura de projetos complexos com agentes
Projeto de exemplo: `ch14-end` → `ch15-end` (apenas documentos de arquitetura).
1. O que muda quando há vários repositórios, serviços, equipes e ambientes
2. Mapa de responsabilidades: humanos, agentes, automações
3. Pontos de controle: onde um humano precisa aprovar
4. Ambientes (dev, staging, produção) e o que o agente pode tocar em cada um
5. Projetando o sistema do Capítulo 31
- Exercícios: desenhar o mapa de responsabilidades de um sistema real.

### Capítulo 16 — MCP: o protocolo que conecta tudo
Projeto de exemplo: `ch15-end` → `ch16-end`.
1. O problema que o MCP resolve
2. Conceitos: cliente, servidor, ferramentas, recursos, prompts
3. Instalando e configurando servidores; escopos de configuração
4. Servidores prontos vs. próprios: critérios de escolha e confiança
5. Privilégio mínimo: limitando o que cada servidor pode fazer
- Exercícios: conectar um servidor pronto ao projeto e auditar suas ferramentas.

### Capítulo 17 — Construindo seu próprio servidor MCP
Projeto de exemplo: `ch16-end` → `ch17-end` (servidor MCP do projeto).
1. Quando vale construir: APIs internas, bancos, instrumentos de laboratório
2. Estrutura mínima de um servidor
3. Projetando ferramentas: granularidade, nomes, descrições, erros
4. Testando o servidor isoladamente e com o agente
5. Distribuição e versionamento
- Exercícios: adicionar uma ferramenta ao servidor; melhorar descrições ruins.

### Capítulo 18 — Bancos de dados e dados em escala
Projeto de exemplo: `ch17-end` → `ch18-end`.
1. Consultas assistidas: do pedido em linguagem natural ao SQL revisado
2. Modelagem e migrações com revisão humana
3. Ambientes de leitura vs. escrita; protegendo produção
4. Dados grandes sem estourar o contexto: amostragem, agregação, scripts
5. Dados sensíveis (aprofundado no Capítulo 29)
- Exercícios: escrever e revisar uma migração; analisar um conjunto grande via script.

### Capítulo 19 — Navegador, APIs e documentação externa
Projeto de exemplo: `ch18-end` → `ch19-end`.
1. Automação de navegador para testes de interface
2. Raspagem legítima: termos de uso, robots.txt, limites de taxa
3. Integrando APIs de terceiros com o agente
4. Documentação atualizada: buscando a fonte certa em vez de confiar na memória do modelo
5. Conteúdo externo como risco (prompt injection; ver Capítulo 29)
- Exercícios: teste de interface automatizado; integração com uma API pública.

## Bloco E — Escala e paralelismo

### Capítulo 20 — Subagentes e divisão de trabalho
Projeto de exemplo: `ch19-end` → `ch20-end`.
1. O que são subagentes e por que existem (contexto isolado)
2. Quando delegar e quando não
3. Subagentes especializados: revisor, testador, pesquisador
4. Evitando conflitos e trabalho duplicado
5. Custo e qualidade da delegação
- Exercícios: criar um subagente revisor e compará-lo à revisão na sessão principal.

### Capítulo 21 — Trabalho em paralelo com worktrees e múltiplas sessões
Projeto de exemplo: `ch20-end` → `ch21-end`.
1. Por que paralelizar e os riscos
2. Git worktrees: branches isoladas em diretórios separados
3. Orquestrando várias sessões
4. Integrando os resultados: merge, conflitos, revisão
5. Limites humanos: quantas frentes você consegue revisar
- Exercícios: três tarefas independentes em paralelo, integradas ao final.

### Capítulo 22 — Monorepos, multi-repos e bases de código legadas
Projeto de exemplo: não se aplica (repositórios de apoio).
1. Contexto em projetos enormes: o que o agente consegue ver
2. CLAUDE.md por módulo
3. Multi-repos: dando ao agente a visão do todo
4. Código legado: entender antes de mudar, testes de caracterização
5. Migração incremental (estrangulamento, módulo a módulo)
- Exercícios: estratégia de migração para um módulo legado de exemplo.

## Bloco F — Automação e produção

### Capítulo 23 — Modo headless e Claude Code em scripts
Projeto de exemplo: `ch21-end` → `ch23-end`.
1. Execução não interativa: quando faz sentido
2. Saída estruturada e como consumi-la
3. Claude Code em Makefile, scripts de shell e pipelines de dados
4. Permissões e segurança sem humano na sessão
5. Tratamento de erros e idempotência
- Exercícios: script que gera um relatório a partir do projeto; integração num pipeline.

### Capítulo 24 — Integração com GitHub e CI/CD
Projeto de exemplo: `ch23-end` → `ch24-end`.
1. O agente no fluxo do GitHub: issues, PRs, comentários
2. Revisão automática de PRs
3. Triagem de issues
4. Corrigindo builds quebrados
5. GitHub Actions com Claude Code
6. Regras de aprovação: o que nunca é automático
- Exercícios: workflow de revisão de PR no repositório do exemplo.

### Capítulo 25 — Containers, nuvem e infraestrutura como código
Projeto de exemplo: `ch24-end` → `ch25-end`.
1. Docker com o agente: Dockerfiles, compose, depuração
2. Terraform e IaC: planos revisados antes de aplicar
3. Deploy em nuvem (AWS, GCP, Azure): princípios comuns
4. Ambientes efêmeros
5. Credenciais de nuvem: escopo, expiração, isolamento
- Exercícios: containerizar o exemplo; revisar um plano de IaC com mudanças destrutivas.

### Capítulo 26 — Agent SDK: construindo seus próprios agentes
Projeto de exemplo: `ch25-end` → `ch26-end`.
1. Quando ir além do Claude Code
2. Arquitetura de um agente: ciclo, ferramentas, memória
3. Um agente mínimo, passo a passo
4. Ferramentas e permissões no SDK
5. Avaliação: como saber se o agente funciona
- Exercícios: agente especializado para uma tarefa do projeto, com um conjunto de avaliação.

### Capítulo 27 — Tarefas agendadas e agentes de longa duração
Projeto de exemplo: `ch26-end` → `ch27-end`.
1. Rotinas recorrentes: o que automatizar
2. Agendamento (local e na nuvem)
3. Retomando trabalho: estado, checkpoints, registros de progresso
4. Notificações e relatórios
5. Falhas silenciosas e monitoramento
- Exercícios: rotina semanal de manutenção do projeto com relatório.

## Bloco G — Equipes e governança

### Capítulo 28 — Claude Code em equipe
Projeto de exemplo: não se aplica.
1. Convenções compartilhadas: CLAUDE.md e configurações versionadas
2. Skills e comandos da organização
3. Onboarding de pessoas novas com o agente
4. Revisão humana obrigatória: onde e como
5. Cultura: autoria, responsabilidade, transparência sobre uso de IA
- Exercícios: proposta de guia de uso para uma equipe.

### Capítulo 29 — Segurança, privacidade e conformidade
Projeto de exemplo: não se aplica (exemplos pontuais).
1. Modelo de ameaças para agentes
2. Prompt injection vindo de fontes externas
3. Dados sensíveis: pessoais, clínicos, de pesquisa
4. LGPD e conformidade: o que considerar (sem aconselhamento jurídico)
5. Auditoria de ações do agente
6. Políticas organizacionais
- Exercícios: identificar vetores de injeção em cenários; redigir uma política mínima.

### Capítulo 30 — Custos, métricas e avaliação de resultados
Projeto de exemplo: não se aplica.
1. Uso de tokens e custo: medir antes de otimizar
2. Produtividade real vs. percebida
3. Métricas úteis e métricas enganosas
4. Reconhecendo quando o agente atrapalha
5. Um processo de avaliação para sua equipe
- Exercícios: desenhar um experimento simples para medir impacto no próprio trabalho.

## Fechamento da Parte II

### Capítulo 31 — Estudo de caso integrador
Projeto de exemplo: `ch27-end` → `ch31-end`.
1. Do projeto da Parte I ao sistema completo: requisitos
2. Banco de dados e migrações
3. Servidor MCP próprio
4. CI/CD e revisão automática
5. Deploy na nuvem
6. Subagentes no fluxo de desenvolvimento
7. Rotinas agendadas
8. Retrospectiva: custos, riscos, lições
- Exercícios: estender o sistema com uma funcionalidade nova, do plano ao deploy.

### Capítulo 32 — O futuro do desenvolvimento com agentes
Projeto de exemplo: não se aplica.
1. Tendências observáveis (sem previsões infundadas)
2. Limites atuais
3. O papel em mudança de desenvolvedores e pesquisadores
4. Competências que continuam essenciais
5. Como continuar aprendendo

---

## Apêndices (`manuscript/appendices/`)

- **A — Referência de comandos e atalhos** (versionada, com data de verificação)
- **B — Configurações e arquivos** (locais, precedência, exemplos)
- **C — Modelos prontos** (CLAUDE.md, comandos, hooks, subagentes)
- **D — Glossário pt-BR / inglês**
- **E — Solução de problemas comuns**
