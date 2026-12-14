# AGENTS.md: regras para agentes de IA no Artemis

Fonte única de regras para Codex, Gemini, Claude e GPT. `CLAUDE.md` e `GEMINI.md` só importam este arquivo. Vale para pessoas e agentes. Em português.

## O que é o Artemis

Plataforma que usa IA para apoiar mulheres em STEM com análise de currículo, inteligência salarial, oportunidades, desenvolvimento de carreira, simulação de negociação e orientação sobre direitos, sempre citando as fontes. O Grupo 11 (Camila, Amanda, Ana Julia, Eduarda) constrói tudo em 5 repositórios da org `ArtemisHubApp`. Este repo (`artemishub_orchestration`) só guarda regras, skills e scripts; o código mora nos submódulos. Definição do produto: [PDR](artemishub_docs/docs/01-definicoes/README.md).

## Repositórios

| Pasta | Responsabilidade | Stack | Como rodar |
|---|---|---|---|
| `artemishub_docs` | Documentação, ADRs e kanban | MkDocs | `pip install -r requirements.txt` e `mkdocs serve` |
| `artemishub_frontend` | Interface web | React 19, Vite, TypeScript, Tailwind 4 (em construção, [frontend#2](https://github.com/ArtemisHubApp/artemishub_frontend/issues/2)) | ver o README do repo |
| `artemishub_backend` | API, contas, conversas e sessão | Python 3.12, FastAPI, Postgres 16, uv | `uv run pytest -q` (Docker ligado); para rodar, ver o README |
| `artemishub_agents` | Sistema multiagentes LLM e modelos de ML | Python 3.12+, uv, DVC | `uv run pytest` |
| `artemishub_rag` | Base de conhecimento com citações | Python 3.11 a 3.13, ChromaDB, uv | `python -m artemis_rag.demo` e `python -m artemis_rag.query "<pergunta>"` (com `uv run` na frente) |

Arquitetura ([ADR-012](artemishub_docs/docs/adr/012-implantacao-e-pipelines-de-dados.md), diagramas em [Visões C4](artemishub_docs/docs/arquitetura/visoes-c4.md)):

- **Plano de serviço** (o que a usuária usa): frontend (PWA) → gateway → backend → agents, com o RAG e as tabelas da RAIS dentro da imagem dos agents. O leitor de currículo (PDF e foto) é um container isolado, chamado pelo backend. Dados pessoais ficam só no Postgres do backend.
- **Plano de dados** (batch): DAGs do Airflow, rodando efêmeras no GitHub Actions, atualizam o índice do RAG e as tabelas da RAIS e publicam com DVC no DagsHub. O CI coloca esses artefatos na imagem dos agents.

## Regra de ouro

Quer mexer em `X`? Leia `X/AGENTS.md` (ou o `X/README.md`, se ainda não existir) antes. O PR vai para o repo do submódulo, nunca para o orquestrador (exceto regras, skills e scripts daqui). Em dúvida sobre o estado de um repo, rode `python scripts/status.py`.

Mudança no próprio orquestrador (regras, skills, scripts): issue e branch `<tipo>/<nº>-<slug>` a partir de `staging` neste repo, e PR para `staging`.

## Regras de SDD

Inegociáveis. Antes de qualquer tarefa, abra `.agents/skills/artemis-sdd/SKILL.md` e siga. Claude recebe o Superpowers pelo plugin; os demais agentes abrem `.agents/skills/<skill>/SKILL.md` e seguem.

1. **Toda tarefa tem uma issue associada** (rastreabilidade). Nada de código, doc ou configuração sem issue no kanban. Se não existir, crie (`gh issue create`) ou peça o número antes de começar.
2. Classifique a tarefa (S0 a S3) e diga o porquê em uma linha. Siga o fluxo na profundidade do tamanho: `brainstorming` → spec → `writing-plans` → `test-driven-development` → `subagent-driven-development` ou `executing-plans` → `requesting-code-review` → `finishing-a-development-branch`.
3. Spec e plano ficam no repo do submódulo afetado, em `docs/superpowers/specs/` e `docs/superpowers/plans/`, no mesmo PR. Nunca aqui.
4. Teste antes do código quando o comportamento muda.
5. PR com `Closes #<nº>`, revisado por outra integrante.
6. **Docs sempre atualizadas** quando algo relevante muda (comportamento, comando, configuração, arquitetura, dependência): README e `AGENTS.md` do repo, `artemishub_docs` e ADR quando couber, no mesmo PR. Isso inclui o **site no GitHub Pages**: se a mudança altera algo que o site descreve (arquitetura, RAG, como trabalhamos, guias), abra também um PR no `artemishub_docs` atualizando a página, e cite os dois PRs um no outro. O site publica a partir da `main` do `docs`. PR que muda algo relevante sem tocar em doc diz por quê na descrição.
7. **Skills só no orquestrador.** Repo filho não guarda cópia de skills. Skill nova ou alterada é PR aqui. A fonte editável da `artemis-sdd` é `.agents/skills/artemis-sdd/`; depois de editar, rode `python scripts/sync_skills.py`.

Skills disponíveis (`.agents/skills/`): `artemis-sdd`, `brainstorming`, `writing-plans`, `test-driven-development`, `subagent-driven-development`, `executing-plans`, `dispatching-parallel-agents`, `requesting-code-review`, `receiving-code-review`, `systematic-debugging`, `verification-before-completion`, `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`, `using-superpowers`, `diagnosing-superpowers`.

## Branches e worktrees

Todo trabalho nasce numa worktree com branch própria, criada a partir de `origin/staging`. Todos os repos têm `staging`, que é a branch padrão: o PR vai para `staging`, sempre revisado, e a `main` (produção; o site do docs publica a partir dela) só recebe o PR `release: <data>` de `staging` para `main`, com merge commit. Ao mesclar o release, o workflow `Release` cria sozinho a tag e a release no GitHub, apontando para a `main` (regras em Higiene do GitHub, item 8); também dá para dispará-lo à mão (Actions → Release).

```
python scripts/worktree.py new <repo> <tipo>/<nº>-<slug>
```

- Exemplo: `python scripts/worktree.py new rag feat/20-ocr-diretrizes`.
- Nome da branch: `feat|fix|chore|docs|refactor|test|ci` + `/<nº da issue>-<slug em minúsculas>`.
- A worktree fica fora de qualquer repo, em `../artemishub-worktrees/<repo>/<branch>/`.
- Nunca commite direto em `staging` nem em `main`.
- Se o repo ainda não tem `staging`, o script avisa e usa `main`.
- A branch nova não segue nenhuma remota. No primeiro push, publique com `git push -u origin <tipo>/<nº>-<slug>`; depois, `git push` e `git pull` simples funcionam.

## Como abrir o agente numa tarefa

Abra o agente na raiz do orquestrador (para ele ler este `AGENTS.md` e as skills) e dê acesso à pasta da worktree, `../artemishub-worktrees/<repo>/<branch>/`:

- Claude Code: `claude --add-dir <caminho>` ou, já dentro da sessão, `/add-dir <caminho>`.
- Gemini CLI: `gemini --include-directories <caminho>`.
- Codex CLI: `codex --add-dir <caminho>`.

Os nomes das opções mudam entre versões: confira a opção na documentação da sua versão. Peça ao agente para editar e rodar comandos só dentro da worktree.

## Higiene do GitHub

1. Uma issue, uma branch, um PR. Renomeie branches de nome automático (`claude/...`, `codex/...`) antes de abrir o PR.
2. Commits e título de PR em Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`, `ci:`; `release:` só no PR `staging → main`), em português depois dos dois-pontos.
3. Merge: squash nos PRs para `staging`; a release `staging` → `main` usa merge commit, nunca squash.
4. PR pequeno, idealmente abaixo de uns 400 linhas alteradas (sem lockfiles e dados). Abra como draft enquanto estiver em andamento.
5. Nunca `push --force` em `staging` ou `main`, nunca commitar `.env`, dados pessoais reais ou arquivos grandes fora do DVC.
6. Depois do merge, apague a branch e a worktree: `python scripts/worktree.py prune --yes` (sem `--yes` é só um ensaio; worktree sem commit próprio nunca é removida). Faxina de branches antigas: `python scripts/branches.py`. **Na promoção para a `main` a limpeza é automática:** ao mesclar o PR `release:`, o workflow `Release` apaga no remoto as branches cujo PR foi mergeado com a mesma ponta e já estão na `main` (`scripts/limpar_branches.py`; branch com PR aberto, sem PR mergeado ou ainda só na `staging` fica, e o log traz o SHA de cada apagada). Worktrees e branches locais continuam com o `prune`.
7. Formulários de issue, template de PR e labels padrão vêm do repo da org `ArtemisHubApp/.github`; não crie cópias nos repos. Sincronize as labels com `python3 scripts/labels.py --apply` a partir de um clone dele (sem `--apply` é só um ensaio).
8. **Releases em SemVer** ([ADR-013](artemishub_docs/docs/adr/013-semver-e-releases.md)), iguais nos 6 repos, criadas pelo workflow reutilizável `release-reutilizavel.yml` deste repo:
   - **Tag** `vX.Y.Z`, começando em `v0.1.0`. A versão sai dos títulos dos PRs desde a release anterior: `feat!:` ou `BREAKING CHANGE` sobe o major (antes da `1.0.0`, o minor); algum `feat:` sobe o minor; o resto, o patch. Por isso o título do PR em Conventional Commits importa.
   - **Nome** `vX.Y.Z · <tema>`, com o tema do título do PR de release (`release: <tema>`, por exemplo `release: currículo por PDF ou foto`).
   - **Notas** geradas por seção (Novidades, Correções, Documentação, CI e manutenção), cada linha com o PR e a autora, e o link de comparação com a versão anterior. Não edite à mão; se faltar algo, corrija o título do PR.
   - **Imagens no GHCR:** o `release-reutilizavel.yml` expõe os outputs `versao` (`vX.Y.Z`) e `alvo` (SHA do commit). Nos repos com imagem Docker (`agents`, `frontend`, `backend`), o `release.yml` encadeia um job `imagem` (`needs: release`) chamando o `image.yml` local via `workflow_call`, porque tags criadas com `GITHUB_TOKEN` não disparam workflows de `push: tags:`; assim a imagem recebe `X.Y.Z` e `X.Y` além de `latest`, `main` e `sha-…`.
   - **Oráculo em validação:** `deploy/agents-validacao.json` documenta a escala temporária e as sondas dos agents. Siga o README, preserve `INTENCAO_LLM` e as referências a segredos. Confira `tests/test_sondas_agents.py` ao mudar o perfil.
   - **Migrações no deploy:** `artemis-migrate` roda antes de atualizar `artemis-backend`; toda migração precisa ser retrocompatível com a versão anterior ainda no ar (padrão expand/contract).

## Código limpo

Regras completas, com os 4 princípios (pense antes, simplicidade, mudança cirúrgica, guiado por objetivo) e a clean architecture hexagonal, em [codigo-limpo.md](.agents/skills/artemis-sdd/references/codigo-limpo.md). Resumo:

- Nomes que dizem a intenção, funções curtas, type hints em funções públicas, erros explícitos, sem código morto.
- Camadas `adapters` → `application` → `domain`; dependências só apontam para dentro.
- Mudança cirúrgica: só migre módulo antigo quando a tarefa já precisa mexer nele.
- A revisão usa esse documento como critério.

## Decisões (ADR)

Toda decisão que muda arquitetura, stack ou processo gera um ADR em `artemishub_docs/docs/adr/` (`NNN-titulo.md` com o próximo número livre, 3 dígitos, no formato do ADR-002: contexto, decisão, alternativas, consequências, status; entrada no `nav` do `mkdocs.yml` e na tabela de `docs/adr/index.md`), no mesmo ciclo da mudança. O agente propõe o rascunho; a equipe aprova no PR. Quando o PR do ADR é aprovado, o status passa de "proposto" para "aceito" **no mesmo PR**, no arquivo e na tabela de `docs/adr/index.md`; um ADR substituído fica "substituído pelo ADR-NNN". O orquestrador não guarda ADRs.

## Kanban

Toda issue, de qualquer repo, entra no mesmo quadro: <https://github.com/orgs/ArtemisHubApp/projects/1/views/2>. Colunas: Backlog → Ready Todo → In Progress → In Review → Testing → Done.

Antes de criar uma issue, procure duplicata em todos os repos, abertas e fechadas, com mais de uma palavra-chave (a tarefa pode estar em outro repo ou com outro nome):

```
gh search issues --owner ArtemisHubApp "<palavras-chave>"
```

- Se já existe uma aberta, use-a: comente o que faltar em vez de criar outra.
- Se já existe uma fechada, leia-a antes: pode já estar pronta. Se for continuação, crie a nova e cite a antiga.
- Em dúvida, pergunte antes de criar. Achou duplicata já criada? Avise as responsáveis; não feche issue de outra pessoa por conta própria.

Toda issue aberta entra no quadro **sozinha**, pelo workflow `Quadro` deste repo (a cada 30 minutos). Precisa dela no quadro agora? Rode `gh project item-add 1 --owner ArtemisHubApp --url <URL da issue>` ou dispare o workflow `Quadro` (Actions → Quadro → Run workflow, com a URL); um agente sem acesso ao Projects, como uma sessão na nuvem, também pode disparar o workflow.

Marque a Semana no card, mova para In Progress ao começar e use `Closes #<nº>` no PR.

Padrão de toda issue (é o que os formulários do repo `.github` produzem):

- **Título** com o prefixo do formulário: `feat:`, `fix:`, `chore:` ou `docs:`, em português depois dos dois-pontos.
- **Corpo** com as seções do formulário (por exemplo: o que resolve, o que fica de fora, critérios de aceite, semana, repositório afetado).
- **Labels** `tipo: …`, `semana-N` e `prioridade: alta|média|baixa`.
- **Responsável** pelo papel de cada uma na [página da equipe](artemishub_docs/docs/sobre/equipe.md): dados e DevOps (Camila), arquitetura e engenharia de software (Amanda), ciência de dados (Ana Julia), ciência de dados e arquitetura (Eduarda).

O workflow usa o secret da org `ADD_TO_PROJECT_PAT` (token com Projects: Read and write). Se ele vencer, as issues param de entrar: gere outro e troque o secret. Detalhes em [kanban.md](artemishub_docs/docs/guias/kanban.md).

## IA e dados

- **Contratos entre repos:** o backend publica `contratos/openapi.json` (para o frontend) e `contratos/*.schema.json` (para os agents e o leitor). Mudou uma fronteira? O schema muda no mesmo PR, com teste de contrato nos dois lados. Mudança incompatível vira uma versão nova (`/v2`).
- **Prompts só no Langfuse:** o código busca o prompt pelo nome e pelo rótulo; nunca cole o texto do prompt no código.
- **Avaliação:** mudou agente, prompt ou RAG? Rode o golden set e a avaliação do RAG e cite o resultado no PR (RNF-11 e RNF-12).
- **Dados e experimentos:** datasets e índices versionados com DVC no DagsHub; experimentos de ML registrados no MLflow; nada de dado pessoal real em dataset, fixture, log ou trace.
- **Dados pessoais:** ficam só no Postgres do backend. Agents e leitor não guardam estado da usuária (o checkpointer da negociação está em [docs#50](https://github.com/ArtemisHubApp/artemishub_docs/issues/50)).

## Segurança

- Nunca commite `.env`, chaves ou tokens. Os repos são públicos.
- Nenhum dado pessoal real em fixtures, exemplos ou logs (LGPD).
- Não cole segredo em prompt nem em issue.

## Submódulos: cuidados

- O checkout local do submódulo pode estar atrasado. Para ver o estado real: `git fetch` e `git show origin/staging:<arquivo>` (ou `origin/main` para produção).
- Atualize tudo com `python scripts/sync.py`; nunca descarte mudança local (sem `reset --hard`, `checkout -- .` nem `clean`). O sync pula repo sujo, em outra branch ou com commit só local.
- Depois do sync, o `git status` do orquestrador mostra os submódulos com "new commits". É normal: não commite esses ponteiros sem querer (evite `git add -A` e `git commit -a` aqui; adicione só os arquivos que você mudou).
- Não crie worktree dentro de um repo; use sempre `scripts/worktree.py`.
- Sem caminhos absolutos e sem links simbólicos (a equipe usa Windows).
- Primeiro uso: `git clone --recurse-submodules https://github.com/ArtemisHubApp/artemishub_orchestration.git` e `python scripts/setup.py`.
