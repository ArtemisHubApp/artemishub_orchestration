import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import demo

ROOT = Path(__file__).resolve().parents[1]
precisa_docker = pytest.mark.skipif(shutil.which("docker") is None, reason="docker ausente")
SERVICOS = {"postgres", "leitor", "indice", "agents", "backend", "frontend"}


def config_do_compose(tmp_path):
    env = tmp_path / "env"
    demo.garantir_env(tmp_path)
    shutil.copy(tmp_path / demo.ARQUIVO_ENV, env)
    saida = subprocess.run(
        ["docker", "compose", "-f", demo.ARQUIVO_COMPOSE, "--env-file", str(env), "config", "--format", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert saida.returncode == 0, saida.stderr
    return json.loads(saida.stdout)


def test_env_nasce_com_segredos_fortes_e_nao_e_trocado(tmp_path):
    caminho = demo.garantir_env(tmp_path)
    valores = dict(linha.split("=", 1) for linha in caminho.read_text().splitlines() if "=" in linha)
    assert set(valores) == set(demo.SEGREDOS)
    assert len(valores["ARTEMIS_JWT_SEGREDO"].encode()) >= 32
    assert all(len(v) >= 16 for v in valores.values())
    assert len(set(valores.values())) == len(valores)
    antes = caminho.read_text()
    assert demo.garantir_env(tmp_path).read_text() == antes  # a senha do banco já existente não pode mudar


def test_env_demo_fica_fora_do_git():
    saida = subprocess.run(["git", "check-ignore", demo.ARQUIVO_ENV], cwd=ROOT, capture_output=True, check=False)
    assert saida.returncode == 0


@precisa_docker
def test_compose_sem_os_segredos_nao_sobe():
    saida = subprocess.run(
        ["docker", "compose", "-f", demo.ARQUIVO_COMPOSE, "--env-file", "/dev/null", "config", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert saida.returncode != 0 and "scripts/demo.py" in saida.stderr


@precisa_docker
def test_compose_tem_todos_os_servicos(tmp_path):
    assert set(config_do_compose(tmp_path)["services"]) == SERVICOS


@precisa_docker
def test_leitor_so_na_rede_interna_e_sem_porta(tmp_path):
    cfg = config_do_compose(tmp_path)
    leitor = cfg["services"]["leitor"]
    assert set(leitor["networks"]) == {"leitor"} and "ports" not in leitor
    assert cfg["networks"]["leitor"]["internal"] is True
    assert "leitor" in cfg["services"]["backend"]["networks"]
    assert "leitor" not in cfg["services"]["agents"].get("networks", {})


@precisa_docker
def test_so_o_frontend_publica_porta_e_so_em_localhost(tmp_path):
    portas = {nome: s["ports"] for nome, s in config_do_compose(tmp_path)["services"].items() if "ports" in s}
    assert list(portas) == ["frontend"]
    assert portas["frontend"][0]["host_ip"] == "127.0.0.1"


@precisa_docker
def test_codigo_dos_submodulos_entra_so_para_leitura(tmp_path):
    for nome in ("agents", "backend", "frontend", "indice"):
        montagens = config_do_compose(tmp_path)["services"][nome]["volumes"]
        codigo = [m for m in montagens if m["target"] in ("/app", "/src")]
        assert codigo and all(m.get("read_only") for m in codigo), nome


def test_compose_sem_segredo_escrito_nem_caminho_absoluto():
    texto = (ROOT / demo.ARQUIVO_COMPOSE).read_text(encoding="utf-8")
    assert "/Users/" not in texto and "C:\\" not in texto
    for linha in texto.splitlines():
        if any(chave in linha for chave in ("PASSWORD", "SEGREDO", "TOKEN")) and ":" in linha:
            assert "${" in linha, linha


def test_curriculo_ficticio_de_demonstracao_e_um_pdf_pequeno():
    pdf = (ROOT / "demo" / "curriculo-ficticio.pdf").read_bytes()
    assert pdf.startswith(b"%PDF-") and len(pdf) < 20_000


def _repo_com_arquivo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    ambiente = {
        **os.environ,
        "GIT_AUTHOR_NAME": "T",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "T",
        "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }

    def rodar(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=ambiente)

    rodar("init", "-q", "-b", "staging")
    (repo / "app.txt").write_text("versão commitada")
    rodar("add", "app.txt")
    rodar("commit", "-q", "-m", "um")
    return repo


def test_copia_limpa_usa_o_commit_e_nao_as_mudancas_locais(tmp_path):
    repo = _repo_com_arquivo(tmp_path)
    (repo / "app.txt").write_text("mudança local não commitada")
    destino = tmp_path / "copia"
    sha = demo.copiar_fonte(repo, destino, "HEAD")
    assert (destino / "app.txt").read_text() == "versão commitada" and len(sha) >= 7
    assert not (destino / ".git").exists()


def test_copia_leva_as_chaves_env_do_repo_e_refaz_a_pasta(tmp_path):
    repo = _repo_com_arquivo(tmp_path)
    (repo / ".env").write_text("LLM_API_KEY=falsa")
    destino = tmp_path / "copia"
    destino.mkdir()
    (destino / "velho.txt").write_text("sobra")
    demo.copiar_fonte(repo, destino, "HEAD")
    assert (destino / ".env").read_text() == "LLM_API_KEY=falsa" and not (destino / "velho.txt").exists()


def test_fontes_do_compose_batem_com_os_submodulos():
    assert {r for r, _ in demo.FONTES.values()} == {
        "artemishub_agents",
        "artemishub_backend",
        "artemishub_frontend",
        "artemishub_rag",
    }
    texto = (ROOT / demo.ARQUIVO_COMPOSE).read_text(encoding="utf-8")
    assert all(variavel in texto for _, variavel in demo.FONTES.values())


def test_pasta_das_copias_fica_fora_do_git():
    saida = subprocess.run(["git", "check-ignore", ".demo/fontes/x"], cwd=ROOT, capture_output=True, check=False)
    assert saida.returncode == 0
