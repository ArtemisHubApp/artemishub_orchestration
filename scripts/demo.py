"""Sobe o sistema completo na sua máquina (plano B da apresentação): `python scripts/demo.py [subir|parar|apagar]`.

Monta uma cópia limpa da `staging` de cada repositório em `.demo/fontes` (não mexe nas suas pastas de submódulo,
nem nas mudanças que estiverem nelas), cria o `.env.demo` com segredos aleatórios na primeira vez e roda o
`docker-compose.demo.yml`. Nenhuma conta de nuvem é necessária. Para usar as pastas como estão, `--local`.
"""

from __future__ import annotations

import argparse
import io
import secrets
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from artemis_repos import ROOT, git

ARQUIVO_COMPOSE = "docker-compose.demo.yml"
ARQUIVO_ENV = ".env.demo"
PASTA_FONTES = Path(".demo") / "fontes"
ENDERECO = "http://localhost:5173"
# serviço do compose -> (submódulo, variável de pasta do compose)
FONTES = {
    "agents": ("artemishub_agents", "ARTEMIS_AGENTS_DIR"),
    "backend": ("artemishub_backend", "ARTEMIS_BACKEND_DIR"),
    "frontend": ("artemishub_frontend", "ARTEMIS_FRONTEND_DIR"),
    "rag": ("artemishub_rag", "ARTEMIS_RAG_DIR"),
}
CHAVES = ".env"  # as chaves do LLM e do Langfuse, se a pessoa tiver: acompanham a cópia
SEGREDOS = {  # nome: bytes aleatórios (o JWT exige 32 bytes ou mais)
    "POSTGRES_PASSWORD": 24,
    "ARTEMIS_JWT_SEGREDO": 48,
    "ARTEMIS_AGENTS_TOKEN": 24,
    "ARTEMIS_LEITOR_TOKEN": 24,
}


def garantir_env(raiz: Path = ROOT) -> Path:
    """Cria o `.env.demo` se não existir; nunca troca um que já existe (o banco guardaria a senha antiga)."""
    caminho = raiz / ARQUIVO_ENV
    if not caminho.exists():
        linhas = [f"{nome}={secrets.token_urlsafe(tamanho)}" for nome, tamanho in SEGREDOS.items()]
        caminho.write_text("# Segredos só desta máquina. Nunca commite.\n" + "\n".join(linhas) + "\n", encoding="utf-8")
    return caminho


def copiar_fonte(repo: Path, destino: Path, ref: str) -> str:
    """Extrai o conteúdo de `ref` (sem o histórico) em `destino`, trazendo as chaves `.env` do repo, se houver."""
    saida = subprocess.run(["git", "archive", "--format=tar", ref], cwd=repo, capture_output=True, check=True)
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(saida.stdout)) as pacote:
        pacote.extractall(destino, filter="data")  # recusa caminho fora da pasta e links perigosos
    if (repo / CHAVES).is_file():
        shutil.copy(repo / CHAVES, destino / CHAVES)
    return git("rev-parse", "--short", ref, cwd=repo)


def preparar_fontes(raiz: Path = ROOT, base: str = "staging", local: bool = False) -> dict[str, str]:
    """Variáveis de pasta para o compose. Padrão: cópia limpa da `staging`; `local`: as pastas do submódulo."""
    pastas: dict[str, str] = {}
    for servico, (repo, variavel) in FONTES.items():
        pasta = raiz / repo
        if local:
            print(f"  {repo}: pasta local como está ({git('branch', '--show-current', cwd=pasta, check=False)})")
            pastas[variavel] = str(pasta)
            continue
        subprocess.run(["git", "fetch", "--quiet", "origin", base], cwd=pasta, check=False)  # sem rede: usa o que há
        sha = copiar_fonte(pasta, raiz / PASTA_FONTES / servico, f"origin/{base}")
        print(f"  {repo}: {base} {sha}")
        pastas[variavel] = str(raiz / PASTA_FONTES / servico)
    return pastas


def compose(*args: str, raiz: Path = ROOT, ambiente: dict[str, str] | None = None) -> int:
    import os

    comando = ["docker", "compose", "-f", ARQUIVO_COMPOSE, "--env-file", ARQUIVO_ENV, *args]
    return subprocess.run(comando, cwd=raiz, check=False, env={**os.environ, **(ambiente or {})}).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "acao",
        nargs="?",
        default="subir",
        choices=["subir", "parar", "apagar"],
        help="subir (padrão), parar (mantém os dados) ou apagar (remove também o banco e o índice)",
    )
    parser.add_argument("--local", action="store_true", help="usa as pastas dos submódulos como estão")
    args = parser.parse_args(argv)
    garantir_env()
    if args.acao in ("parar", "apagar"):
        return compose("down", *(["--volumes"] if args.acao == "apagar" else []), ambiente=_pastas_existentes())
    print("Versões usadas:")
    pastas = preparar_fontes(local=args.local)
    print(
        f"\nO primeiro start baixa imagens, dependências e o modelo do RAG: leva vários minutos.\n"
        f"Quando o frontend avisar que está no ar, abra {ENDERECO} (não use 127.0.0.1).\n"
    )
    return compose("up", "--build", ambiente=pastas)


def _pastas_existentes(raiz: Path = ROOT) -> dict[str, str]:
    """Para parar, o compose só precisa que as variáveis de pasta existam; qualquer valor serve."""
    return {variavel: str(raiz / PASTA_FONTES / servico) for servico, (_, variavel) in FONTES.items()}


if __name__ == "__main__":
    sys.exit(main())
