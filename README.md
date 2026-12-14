# artemishub_orchestration

Repo guarda-chuva do **Artemis** (Grupo 11, Residência de IA). Reúne os 5 repositórios como submódulos e guarda, num lugar só, as regras para agentes de IA (`AGENTS.md`), as skills de SDD e os scripts do dia a dia. O código do produto mora nos submódulos; aqui não se commita código de aplicação.

| Pasta | O que é |
|---|---|
| `artemishub_docs` | Documentação, ADRs e kanban |
| `artemishub_frontend` | Interface web (em construção) |
| `artemishub_backend` | API: contas, conversas e sessão |
| `artemishub_agents` | Multiagentes LLM e modelos de ML |
| `artemishub_rag` | Base de conhecimento com citações |

**Arquitetura:** a decisão de implantação e dos pipelines de dados está no [ADR-012](https://artemishubapp.github.io/artemishub_docs/adr/012-implantacao-e-pipelines-de-dados/), e os diagramas (contexto, containers, componentes, implantação e a sequência de uma pergunta) estão nas [Visões C4](https://artemishubapp.github.io/artemishub_docs/arquitetura/visoes-c4/). Toda a documentação, com o PDR e os ADRs, fica no [site do projeto](https://artemishubapp.github.io/artemishub_docs/).

## Primeiro uso

Precisa de Git e Python 3.11 ou mais novo (só biblioteca padrão; funciona em Windows, macOS e Linux).

```bash
git clone --recurse-submodules https://github.com/ArtemisHubApp/artemishub_orchestration.git
cd artemishub_orchestration
python scripts/setup.py
```

Abra a pasta no seu agente (Claude Code, Codex, Gemini CLI). Ele lê o `AGENTS.md` sozinho; no Claude Code, aceite o pedido para instalar o plugin Superpowers.

## Comandos

| Comando | Atalho `make` | Para que serve |
|---|---|---|
| `python scripts/setup.py` | `make setup` | Baixa os submódulos e deixa cada um na branch base |
| `python scripts/sync.py` | `make sync` | Atualiza os submódulos sem descartar mudanças locais |
| `python scripts/status.py` | `make status` | Mostra branch, mudanças, adiantamento e worktrees de cada repo |
| `python scripts/worktree.py new <repo> <tipo>/<nº>-<slug>` | `make worktree REPO=<repo> BRANCH=<tipo>/<nº>-<slug>` | Cria uma worktree a partir de `origin/staging` |
| `python scripts/worktree.py list` | - | Lista as worktrees |
| `python scripts/worktree.py prune` | `make prune` | Ensaio: mostra as worktrees de branches já mergeadas que seriam removidas |
| `python scripts/worktree.py prune --yes` | `make prune-yes` | Remove essas worktrees (nunca uma sem commit próprio ou com mudanças) |
| `python scripts/branches.py` | `make branches` | Lista branches mergeadas nos repos (`--delete` apaga, com confirmação) |
| `python scripts/sync_skills.py` | - | Copia `artemis-sdd` de `.agents/skills/` (fonte) para `.claude/skills/` (cópia gerada) |

## Como trabalhar

1. Toda tarefa tem uma issue no [quadro](https://github.com/orgs/ArtemisHubApp/projects/1/views/2). Use os formulários de issue (o padrão está no `AGENTS.md`, seção Kanban). A issue entra no quadro sozinha pelo workflow `Quadro` (ver abaixo).
2. Crie a worktree: `python scripts/worktree.py new rag feat/20-ocr-diretrizes`.
3. Trabalhe lá, com o agente seguindo o `AGENTS.md` (veja abaixo como abrir o agente). No primeiro push, publique a branch com `git push -u origin <tipo>/<nº>-<slug>` e abra o PR para `staging` com `Closes #<nº>`.
4. Depois do merge, `python scripts/worktree.py prune --yes` (sem `--yes` é um ensaio que só lista).

## Branches e release

Todos os repos têm `staging`, que é a branch padrão; a `main` é produção (o site do docs publica a partir dela). Os PRs vão para `staging` com squash. Quando a `staging` estiver estável, abra o PR `release: <data>` de `staging` para `main` e mescle com **merge commit**. O workflow `Release` cria sozinho a release em **SemVer** (`vX.Y.Z`, nome `vX.Y.Z · <tema>` e notas por seção), apontando para a `main`. A versão sai dos títulos dos PRs: `feat!:` sobe o major (o minor antes da `1.0.0`), `feat:` o minor e o resto o patch ([ADR-013](https://artemishubapp.github.io/artemishub_docs/adr/013-semver-e-releases/)). Nos repos que publicam imagem Docker (`agents`, `frontend`, `backend`), o `release.yml` passa os outputs `versao` e `alvo` para o `image.yml` via `workflow_call`, publicando as tags `X.Y.Z` e `X.Y` no GHCR junto com `latest`, `main` e `sha-…`.

No deploy para o Azure, este repo oferece o `deploy-reutilizavel.yml` via OIDC (`artemis-cd-github`, com 4 credenciais federadas — uma por repositório chamador — restritas a `refs/heads/main`, além da trava `if: github.ref == 'refs/heads/main'`) e o `deploy-manual.yml` (deploy ou rollback em 1 clique por tag SemVer exata, usando `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` e `AZURE_GATEWAY_URL`). Na `staging` atual dos repos de serviço, o `release.yml` ainda termina em `imagem` (apenas o deploy manual opera enquanto este workflow não for publicado na `main` deste repo e os PRs de encadeamento nos filhos — `artemishub_frontend#79` / `#78`, `artemishub_backend#56` / `#55` e `artemishub_agents#125` / `#124` — não forem mesclados, todos exigindo `permissions: { contents: read, id-token: write }`). Cuidados: as migrações do `backend` (`artemis-migrate`) rodam antes do update do app e precisam ser retrocompatíveis (expand/contract), e o `concurrency.group` é isolado por repositório (evite disparar `deploy-manual` durante uma `Release` do mesmo serviço).

## Workflows deste repo

| Workflow | Quando roda | O que faz |
|---|---|---|
| `CI` | PRs e pushes | Testes do orquestrador e validação das skills |
| `Gitleaks` | PRs e pushes | Procura segredos commitados |
| `Python CI` | chamado pelos repos filhos | CI reutilizável: lint, testes, título do PR, sem cópia de skills |
| `Release` | merge de um PR `release:` na `main`, e à mão | Chama o `release-reutilizavel.yml`: tag SemVer, nome e notas por seção |
| `Release (reutilizável)` | chamado pelo `Release` de cada repo | Calcula a versão com `scripts/release.py`, publica a release, expõe `versao` e `alvo` (para encadear a tag nas imagens Docker) e apaga as branches já promovidas para a `main` (`scripts/limpar_branches.py`) |
| `Deploy no Azure (reutilizável)` | chamado por `workflow_call` (após release na `main`) e pelo deploy manual | Valida parâmetros/SemVer, autentica via OIDC na `main`, roda `artemis-migrate` (para `backend`), atualiza o Container App, aguarda revisão pronta e valida `/api/health` |
| `Deploy manual / rollback no Azure` | disparo manual na `main` | Atualiza ou reverte `gateway`, `backend`, `agents` ou `leitor` para uma tag SemVer publicada no GHCR |
| `Quadro` | a cada 30 minutos e à mão | Inclui no quadro as issues abertas da org; à mão, com `incluir_fechadas`, inclui também as fechadas em Done. Usa o secret da org `ADD_TO_PROJECT_PAT` |

### Escala e sondas do Oráculo

O [perfil de validação dos agents](deploy/agents-validacao.json) é uma referência manual exclusiva de `artemis-agents`. Confira o campo `app` antes de copiar os valores de `scale` e `probes`. O workflow atualiza só a imagem. Ele não aplica esse arquivo nem ativa uma réplica paga a cada release.

1. No Azure, confirme a assinatura, o grupo `Artemis` e o aplicativo `artemis-agents`. Registre a revisão pronta, o tráfego, a escala e as sondas.
2. Durante a janela autorizada, ajuste apenas `properties.template.scale.minReplicas` para 1. Confira se o portal explicitou a regra HTTP implícita. Preserve máximo, imagem, `INTENCAO_LLM`, demais variáveis, segredos e timeouts das chamadas.
3. Em mudança separada e autorizada, compare as sondas do arquivo com `properties.template.containers[].probes` do contêiner dos agents na porta 8011. Preserve Startup e adicione Readiness e Liveness por tipo. Se houver divergência, revise antes de salvar. Nunca envie o fragmento como definição completa do aplicativo nem substitua a lista de contêineres.
4. Durante a janela, após cada mudança ou deploy, confira a revisão pronta, uma réplica pronta sem reinícios e 100% do tráfego. Se houver regressão, restaure os campos alterados aos valores anteriores e confira novamente. Ao fim da janela, com autorização, restaure o mínimo anterior (0 na #64) para encerrar o custo recorrente da réplica mínima.

Valide o arquivo com `uv run pytest -q tests/test_sondas_agents.py`. O aceite funcional segue o [guia de implantação](https://github.com/ArtemisHubApp/artemishub_docs/blob/main/docs/arquitetura/implantacao.md).

## Como abrir o agente numa tarefa

A worktree fica fora do orquestrador, em `../artemishub-worktrees/<repo>/<branch>/`. Abra o agente na raiz do orquestrador (assim ele lê o `AGENTS.md` e as skills) e dê acesso à pasta da worktree:

- Claude Code: `claude --add-dir <caminho>` ou `/add-dir <caminho>` dentro da sessão.
- Gemini CLI: `gemini --include-directories <caminho>`.
- Codex CLI: `codex --add-dir <caminho>`.

As opções mudam entre versões: confira a opção na documentação da sua versão.

## Sistema completo na sua máquina (plano B da apresentação)

Frontend, backend, agentes, leitor de currículo, índice do RAG e banco, num comando, **sem conta de nuvem**. Só o Docker (Docker Desktop no Windows e no macOS).

```bash
python scripts/demo.py          # sobe (o 1º start leva vários minutos: imagens, dependências e modelo do RAG)
python scripts/demo.py parar    # para, mantendo o banco e o índice
python scripts/demo.py apagar   # para e apaga o banco e o índice
```

Abra **http://localhost:5173** (não `127.0.0.1`: o cookie de sessão depende do endereço). Cadastre-se, converse e, para o currículo, use o arquivo fictício `demo/curriculo-ficticio.pdf`.

- **Versão:** o script monta uma cópia limpa da `staging` de cada repositório em `.demo/` (fora do git), sem tocar nas suas pastas nem nas suas mudanças. `--local` usa as pastas dos submódulos como estão.
- **Segredos:** o `.env.demo` é criado com valores aleatórios na primeira vez. Nunca o commite. Apagar o banco com `apagar` e manter o `.env.demo` é seguro; apagar só o `.env.demo` não, porque o banco guarda a senha antiga.
- **Chaves do LLM e do Langfuse (opcionais):** se existir `.env` em `artemishub_rag` ou `artemishub_agents`, ele vai junto para a cópia. Sem chaves, salário e direitos funcionam com o rascunho padrão, e a análise de currículo avisa que não consegue analisar.
- **Lembrança da conversa:** a demo liga `ARTEMIS_LEMBRANCA_ESTENDIDA`, então o salário e o perfil (jornada, experiência e escolaridade) ditos numa mensagem valem nas seguintes. Precisa da `staging` do backend com o [backend#53](https://github.com/ArtemisHubApp/artemishub_backend/issues/53).
- **Modelo de faixa salarial:** o pacote (`models/faixa_salarial_2025/`) não vai para o Git, então a cópia limpa sobe sem ele e as respostas saem só com a RAIS. Para usá-lo, rode com `--local` e com o pacote dentro de `artemishub_agents/models/` (`dvc pull models/faixa_salarial_2025.dvc` ou `uv run python -m src.modelo_salarial treinar`). Depois do [agents#114](https://github.com/ArtemisHubApp/artemishub_agents/pull/114), o `/health` dos agents mostra `modelo_faixa`.
- **Índice do RAG:** é gerado na primeira vez a partir das fontes oficiais, então precisa de internet nessa vez. Se alguma fonte estiver fora do ar, o índice sai parcial e o sistema segue.
- **Isolamento:** só o frontend abre porta, e só em `localhost`. O leitor fica numa rede interna, sem internet e sem acesso ao banco.
- **Não cobre:** cache das perguntas da demonstração e deploy na nuvem ([backend#6](https://github.com/ArtemisHubApp/artemishub_backend/issues/6)).

Se a tela de currículo não aparecer, a `staging` do frontend ainda não a trouxe. Confira a versão impressa na subida.

## Docker de desenvolvimento (opcional)

Sem Python, uv nem torch na máquina: só o Docker. `docker compose run --rm rag` e `docker compose run --rm agents` usam a pasta do submódulo como volume. `backend` e `frontend` ficam no profile `app` e são só reservas: o sistema completo é o `docker-compose.demo.yml`, acima.

| Comando (funciona em qualquer sistema, inclusive Windows) | Atalho `make` | O que faz |
|---|---|---|
| `docker compose run --rm rag uv run python -m artemis_rag.query "pergunta"` | `make rag-query Q="pergunta"` | Consulta o RAG |
| `docker compose run --rm rag uv run python -m artemis_rag.demo` | `make rag-demo` | Roda a demo do RAG |
| `docker compose run --rm rag uv run pytest -q` (ou `agents`) | `make test-rag` / `make test-agents` | Roda os testes do serviço |
| `docker compose run --rm rag sh` (ou `agents`) | `make shell-rag` / `make shell-agents` | Abre um shell no serviço |
| - | `make help` | Lista todos os atalhos |

As regras completas estão no [AGENTS.md](AGENTS.md).

## Usa ChatGPT no navegador? Anexe o AGENTS.md

O ChatGPT no navegador não enxerga o repo. No começo da conversa, anexe (ou cole) o [AGENTS.md](AGENTS.md) e, se a tarefa pedir, o `SKILL.md` da skill relevante em `.agents/skills/`. Peça: "siga o AGENTS.md anexado".

## Mexendo nas regras ou nas skills

Skills e regras só existem aqui; repos filhos não guardam cópias. Mudou o `AGENTS.md` ou uma skill? Abra um PR neste repo, rode `python scripts/sync_skills.py` e os testes (`python -m pytest`).
