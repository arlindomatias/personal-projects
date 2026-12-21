# Vault Obsidian do Arlindo

Vault pessoal de referências e organização de estudo/carreira (pesquisa acadêmica em neurociência/bioinformática, data science, busca de emprego/postdoc). Escreva sempre em **português**.

## Notas existentes
- `Bioinformática.md` — ferramentas e recursos de bioinfo (análises, estrutural, NLP).
- `Data Science.md` — ferramentas, recursos e material didático de dados/ML/cloud.
- `Pesquisa Geral.md` — ferramentas de pesquisa, material acadêmico e de ilustração.
- `Work.md` — concursos, postdoc/grants, setor privado.
- `Cursos e certificações.md` — cursos e itens para atualizar no currículo.
- `Leituras.md` — livros finalizados e em andamento (com página atual, ex.: `pg 129/452`).
- `Ideias para publicações solo.md` — ideias de artigos.
- `Papers.md` — tabela com todas as referências do Mendeley. **Gerada** a partir de `mendeley.bib` por `../scripts/bib_to_md.py` (`python3 ../scripts/bib_to_md.py mendeley.bib Papers.md`); não edite à mão.

## Convenções (siga o padrão das notas atuais)
1. **Frontmatter** com `tags:` em lista. Tags em uso: `work`, `study`, `tools`, `dev`. Prefira reutilizá-las; só crie tag nova se nenhuma servir.
2. Logo abaixo do frontmatter, um bloco de **wikilinks para notas relacionadas** (`[[Data Science]]`, `[[Work]]`…), seguido de `---`.
3. Seções principais numeradas: `# 1. Ferramentas`, `# 2. Recursos`, `# 3. Material Didático`…, separadas por `---`.
4. Links no formato: `[Nome](url) - descrição curta` (uma linha por link).
5. Em `Leituras.md`, livros como `### Título`, com progresso `pg X/Y` e observações em `Obs:`.

## Regras
- Não apague nem reescreva conteúdo existente sem perguntar; prefira acrescentar.
- Ao adicionar um link, coloque-o na nota e seção mais adequada e evite duplicatas (procure antes).
- Ao criar nota nova, ligue-a com wikilinks nas notas relacionadas (nos dois sentidos).
- Não mexa na pasta `.obsidian/`.
