"""Valida a estrutura dos workflows do GitHub Actions (sem rodar o Actions)."""

import pytest

yaml = pytest.importorskip("yaml")

from conftest import ROOT

WF = ROOT / ".github" / "workflows"


def load(nome: str) -> dict:
    return yaml.safe_load((WF / nome).read_text(encoding="utf-8"))


def gatilhos(wf: dict) -> dict:
    # PyYAML (YAML 1.1) le a chave `on` como booleano True.
    return wf[True] if True in wf else wf["on"]


def runs(job: dict) -> str:
    return "\n".join(s.get("run", "") for s in job["steps"])


def usos(job: dict) -> list[str]:
    return [s["uses"] for s in job["steps"] if "uses" in s]


def test_python_ci_reutilizavel():
    wf = load("python-ci.yml")
    assert "workflow_call" in gatilhos(wf)
    assert set(wf["jobs"]) == {"no-local-skills", "lint", "test", "pr-title", "gitleaks"}
    inputs = gatilhos(wf)["workflow_call"]["inputs"]
    assert inputs["python-versions"]["default"] == '["3.12"]'
    assert inputs["run-pyright"]["type"] == "boolean" and inputs["run-pyright"]["default"] is True


def test_lint_checa_lock_e_locked():
    steps = runs(load("python-ci.yml")["jobs"]["lint"])
    assert "uv lock --check" in steps and "uv sync --locked" in steps and "lint-imports" in steps
    assert "ruff check ." in steps and "ruff format --check ." in steps


def test_lint_import_linter_condicional_e_pyright_advisory():
    steps = load("python-ci.yml")["jobs"]["lint"]["steps"]
    imp = next(s for s in steps if "lint-imports" in s.get("run", ""))
    assert "grep -q" in imp["run"] and "[tool.importlinter]" in imp["run"]
    pyr = next(s for s in steps if "pyright" in s.get("run", ""))
    assert pyr["continue-on-error"] is True and "run-pyright" in pyr["if"]


def test_no_local_skills_cobre_as_4_formas():
    run = load("python-ci.yml")["jobs"]["no-local-skills"]["steps"][-1]["run"]
    assert all(p in run for p in [".claude/skills", ".agents/skills", "agent/skills", "skills-lock.json"])
    assert "::error::skills ficam no artemishub_orchestration" in run
    assert '[ -e "$p" ] || [ -L "$p" ]' in run  # link simbólico quebrado também conta


def test_test_usa_matriz_de_inputs():
    job = load("python-ci.yml")["jobs"]["test"]
    assert job["strategy"]["matrix"]["python-version"] == "${{ fromJSON(inputs.python-versions) }}"
    assert "uv sync --locked --dev" in runs(job) and "uv run pytest -q" in runs(job)


def test_pr_title_so_em_pull_request():
    job = load("python-ci.yml")["jobs"]["pr-title"]
    assert job["if"] == "github.event_name == 'pull_request'"
    assert job["permissions"] == {"contents": "read", "pull-requests": "read"}
    step = next(s for s in job["steps"] if s["uses"].startswith("amannn/action-semantic-pull-request@v5"))
    tipos = step["with"]["types"].split()
    assert set(tipos) == {"feat", "fix", "chore", "docs", "refactor", "test", "ci", "release"}


def test_gitleaks_historico_completo():
    for nome, job in [("python-ci.yml", load("python-ci.yml")["jobs"]["gitleaks"])]:
        assert "ghcr.io/gitleaks/gitleaks" in runs(job), nome
        assert not any("gitleaks-action" in u for u in usos(job)), nome
        checkout = next(s for s in job["steps"] if s["uses"].startswith("actions/checkout"))
        assert checkout["with"]["fetch-depth"] == 0


def test_imagem_do_gitleaks_fixada():
    import re

    for nome in ["python-ci.yml", "gitleaks.yml"]:
        texto = runs(load(nome)["jobs"]["gitleaks"])
        assert re.search(r"ghcr\.io/gitleaks/gitleaks:v8\.\d+\.\d+ ", texto), nome
        assert "gitleaks:latest" not in texto, nome


def test_todos_os_jobs_com_permissao_minima():
    for nome in ["python-ci.yml", "ci.yml", "gitleaks.yml"]:
        wf = load(nome)
        for job_id, job in wf["jobs"].items():
            perms = job.get("permissions", wf.get("permissions"))
            assert perms and perms.get("contents") == "read", f"{nome}:{job_id}"


def test_ci_do_orquestrador():
    wf = load("ci.yml")
    g = gatilhos(wf)
    assert "edited" in g["pull_request"]["types"] and g["push"]["branches"] == ["staging", "main"]
    assert "pull_request" in wf["concurrency"]["cancel-in-progress"]
    assert set(wf["jobs"]) == {"tests", "skills"}
    tests = wf["jobs"]["tests"]
    checkout = next(s for s in tests["steps"] if s["uses"].startswith("actions/checkout"))
    assert checkout["with"]["submodules"] is False
    r = runs(tests)
    for cmd in ["uv sync --locked --dev", "ruff check", "ruff format --check", "pytest"]:
        assert cmd in r
    r = runs(wf["jobs"]["skills"])
    assert "scripts/validate_skills.py" in r and "scripts/sync_skills.py --check" in r


def test_gitleaks_do_orquestrador():
    wf = load("gitleaks.yml")
    g = gatilhos(wf)
    assert "pull_request" in g and "push" in g
    job = wf["jobs"]["gitleaks"]
    assert "ghcr.io/gitleaks/gitleaks" in runs(job) and " git /repo" in runs(job)
    assert not any("gitleaks-action" in u for u in usos(job))
    assert "edited" in g["pull_request"]["types"]


def test_snippet_do_chamador_tem_permissions_e_edited():
    cab = (WF / "python-ci.yml").read_text(encoding="utf-8").split("name: Python CI")[0]
    assert "permissions: { contents: read, pull-requests: read }" in cab
    assert "edited" in cab


def test_quadro_inclui_issues_da_org():
    """Toda issue aberta da org entra no quadro, por agenda ou disparo manual, sem token no código."""
    wf = load("quadro.yml")
    g = gatilhos(wf)
    assert "schedule" in g and "urls" in g["workflow_dispatch"]["inputs"]
    assert wf["permissions"] == {"contents": "read"}
    passo = wf["jobs"]["incluir"]["steps"][0]
    assert passo["env"]["GH_TOKEN"] == "${{ secrets.ADD_TO_PROJECT_PAT }}"
    r = passo["run"]
    assert "org=ArtemisHubApp" in r and 'gh project item-add 1 --owner "$org"' in r
    assert "--state open" in r
    # Fechadas só no disparo manual, e entram no quadro já em Done.
    assert g["workflow_dispatch"]["inputs"]["incluir_fechadas"]["type"] == "boolean"
    assert "--state closed" in r and "item-edit" in r and '"Done"' in r
    # A entrada do disparo manual chega por variável de ambiente, nunca interpolada no script.
    assert "${{" not in r


def test_release_reutilizavel_apaga_branches_promovidas_sem_derrubar_o_release():
    job = load("release-reutilizavel.yml")["jobs"]["release"]
    assert "scripts/limpar_branches.py" in job["steps"][1]["with"]["sparse-checkout"]
    passo = job["steps"][-1]
    assert passo["name"].startswith("Apagar as branches")
    assert passo["continue-on-error"] is True
    assert "limpar_branches.py" in passo["run"] and "--apagar" in passo["run"]
    assert "--state all" in passo["run"] and "--base origin/main" in passo["run"]
    assert "${{" not in passo["run"]


def test_release_usa_o_reutilizavel_em_semver():
    """Merge de PR `release:` na main (ou disparo manual) chama o workflow reutilizável de release."""
    wf = load("release.yml")
    g = gatilhos(wf)
    assert g["push"]["branches"] == ["main"] and "workflow_dispatch" in g
    assert wf["permissions"] == {"contents": "write", "pull-requests": "read"}
    job = wf["jobs"]["release"]
    assert "release:" in job["if"]
    assert job["uses"] == "./.github/workflows/release-reutilizavel.yml"


def test_release_reutilizavel_cria_tag_semver_com_nome_e_notas():
    wf = load("release-reutilizavel.yml")
    inputs = gatilhos(wf)["workflow_call"]["inputs"]
    assert set(inputs) == {"versao", "alvo", "titulo_release", "ref_scripts"}
    assert inputs["ref_scripts"]["default"] == "main"
    job = wf["jobs"]["release"]
    assert "ArtemisHubApp/artemishub_orchestration" in str(job["steps"][1])
    r = runs(job)
    assert "scripts/release.py" in r and "gh release create" in r
    assert '--target "$alvo"' in r and '--title "$nome"' in r and "--notes-file notas.md" in r
    assert r"^v[0-9]+\.[0-9]+\.[0-9]+$" in r  # só tags SemVer contam como release anterior
    assert "${{" not in r


def test_release_reutilizavel_expoe_versao_e_alvo():
    wf = load("release-reutilizavel.yml")
    outputs = gatilhos(wf)["workflow_call"]["outputs"]
    assert set(outputs) == {"versao", "alvo"}
    assert outputs["versao"]["value"] == "${{ jobs.release.outputs.versao }}"
    assert outputs["alvo"]["value"] == "${{ jobs.release.outputs.alvo }}"
    job = wf["jobs"]["release"]
    assert job["outputs"]["versao"] == "${{ steps.criar.outputs.versao }}"
    assert job["outputs"]["alvo"] == "${{ steps.criar.outputs.alvo }}"
    passo = next(s for s in job["steps"] if s.get("id") == "criar")
    r = passo["run"]
    assert 'echo "versao=$ja_tem" >> "$GITHUB_OUTPUT"' in r
    assert 'echo "versao=$versao" >> "$GITHUB_OUTPUT"' in r
    assert r.count('echo "alvo=$alvo" >> "$GITHUB_OUTPUT"') == 2


def test_deploy_reutilizavel_usa_oidc_migracoes_e_sem_interpolacao():
    wf = load("deploy-reutilizavel.yml")
    inputs = gatilhos(wf)["workflow_call"]["inputs"]
    assert set(inputs) == {
        "servico",
        "versao",
        "azure_client_id",
        "azure_tenant_id",
        "azure_subscription_id",
        "resource_group",
        "gateway_url",
        "timeout_revisao_minutos",
    }
    assert inputs["gateway_url"]["default"] == ""
    assert inputs["timeout_revisao_minutos"]["default"] == "8"
    job = wf["jobs"]["deploy"]
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["timeout-minutes"] == 20
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    assert job["concurrency"]["cancel-in-progress"] is False
    login = next(s for s in job["steps"] if s.get("uses", "").startswith("azure/login@v2"))
    assert login["with"]["client-id"] == "${{ inputs.azure_client_id }}"
    assert login["with"]["tenant-id"] == "${{ inputs.azure_tenant_id }}"
    assert login["with"]["subscription-id"] == "${{ inputs.azure_subscription_id }}"
    r = runs(job)
    assert "${{" not in r
    assert "az extension add --name containerapp" in r
    for servico in ("gateway", "backend", "agents", "leitor"):
        assert servico in r
    assert 'smoke="publico"' in r and 'smoke="nenhum"' in r
    assert 'smoke="revision"' not in r
    assert "ghcr.io/artemishubapp/artemis-" in r
    assert "artemis-migrate" in r
    assert "Running | Processing | Unknown" in r
    assert "az containerapp update" in r
    assert r.index("artemis-migrate") < r.index("az containerapp update")
    assert "latestReadyRevisionName" in r
    assert "/api/health" in r


def test_deploy_manual_dispara_reutilizavel_com_vars_oidc():
    wf = load("deploy-manual.yml")
    inputs = gatilhos(wf)["workflow_dispatch"]["inputs"]
    assert inputs["servico"]["type"] == "choice"
    assert inputs["servico"]["options"] == ["gateway", "backend", "agents", "leitor"]
    assert inputs["versao"]["required"] is True
    assert inputs["timeout_revisao_minutos"]["default"] == "8"
    assert wf["permissions"] == {"contents": "read", "id-token": "write"}
    job = wf["jobs"]["deploy"]
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["uses"] == "./.github/workflows/deploy-reutilizavel.yml"
    assert job["with"]["azure_client_id"] == "${{ vars.AZURE_CLIENT_ID }}"
    assert job["with"]["azure_tenant_id"] == "${{ vars.AZURE_TENANT_ID }}"
    assert job["with"]["azure_subscription_id"] == "${{ vars.AZURE_SUBSCRIPTION_ID }}"
    assert job["with"]["gateway_url"] == "${{ vars.AZURE_GATEWAY_URL }}"
    assert job["with"]["timeout_revisao_minutos"] == "${{ inputs.timeout_revisao_minutos }}"
