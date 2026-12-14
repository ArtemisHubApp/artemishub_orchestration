"""Apaga no remoto as branches já promovidas para a `main` (roda no workflow de release de cada repo).

Uma branch só sai quando há prova de que o trabalho dela está em produção:

- existe um PR **mergeado** cuja ponta (`headRefOid`) é exatamente a da branch, e o commit do merge
  (squash ou merge commit) ou a própria ponta já está na `main`. Sem PR mergeado, a branch fica, mesmo
  com a ponta na `main` (branch recém-criada, ainda sem commit próprio);
- nenhum PR aberto usa a branch como origem ou como destino (PR empilhado);
- `main` e `staging` nunca são apagadas.

Sem `--apagar` é só um ensaio. Com `--apagar`, imprime o SHA de cada branch apagada (para recriar com
`git push origin <sha>:refs/heads/<branch>`). Uso, na raiz do repo com o histórico completo:
`python limpar_branches.py --prs prs.json [--base origin/main] [--apagar]`, onde `prs.json` é a saída de
`gh pr list --state all --json number,state,headRefName,headRefOid,baseRefName,mergeCommit`.
Só biblioteca padrão.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Callable
from pathlib import Path

_PROTEGIDAS = {"main", "staging"}


def decidir(branches: dict[str, str], prs: list[dict], na_main: Callable[[str], bool]) -> dict[str, str]:
    """Devolve {branch: sha} das branches que podem ser apagadas.

    `branches` mapeia nome → SHA da ponta; `na_main(sha)` diz se o commit já está na `main`.
    """
    em_uso = {pr["headRefName"] for pr in prs if pr["state"] == "OPEN"}
    em_uso |= {pr["baseRefName"] for pr in prs if pr["state"] == "OPEN"}
    mergeados = [pr for pr in prs if pr["state"] == "MERGED"]
    apagar = {}
    for nome, sha in branches.items():
        if nome in _PROTEGIDAS or nome in em_uso:
            continue
        promovida = any(
            pr["headRefName"] == nome
            and pr["headRefOid"] == sha
            and (na_main(sha) or ((merge := (pr.get("mergeCommit") or {}).get("oid")) and na_main(merge)))
            for pr in mergeados
        )
        if promovida:
            apagar[nome] = sha
    return apagar


def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)


def _remotas(repo: Path) -> dict[str, str]:
    saida = _git("for-each-ref", "--format=%(refname:strip=3) %(objectname)", "refs/remotes/origin", cwd=repo)
    pares = (linha.split() for linha in saida.stdout.splitlines() if linha.strip())
    return {nome: sha for nome, sha in pares if nome != "HEAD"}


def _na_main(repo: Path, base: str) -> Callable[[str], bool]:
    def conferir(sha: str) -> bool:
        return _git("merge-base", "--is-ancestor", sha, base, cwd=repo).returncode == 0

    return conferir


def limpar(repo: Path, prs: list[dict], base: str = "origin/main", apagar: bool = False) -> dict[str, str]:
    alvo = decidir(_remotas(repo), prs, _na_main(repo, base))
    for nome, sha in alvo.items():
        if not apagar:
            print(f"  ensaio: apagaria {nome} ({sha})")
            continue
        resultado = _git("push", "origin", "--delete", nome, cwd=repo)
        if resultado.returncode == 0:
            print(f"  apagada: {nome} ({sha})")
        else:
            print(f"  falhou ao apagar {nome}: {resultado.stderr.strip()}")
    if not alvo:
        print("  nenhuma branch promovida para apagar.")
    return alvo


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prs", type=Path, required=True)
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--apagar", action="store_true", help="apaga de verdade (sem isso é só um ensaio)")
    args = ap.parse_args()
    limpar(args.repo, json.loads(args.prs.read_text(encoding="utf-8")), args.base, args.apagar)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
