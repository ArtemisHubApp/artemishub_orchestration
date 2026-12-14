"""Limpeza das branches promovidas para a main (scripts/limpar_branches.py)."""

import subprocess
from pathlib import Path

import limpar_branches
from conftest import git


def pr(estado, cabeca, sha, base="staging", merge=None):
    return {
        "state": estado,
        "headRefName": cabeca,
        "headRefOid": sha,
        "baseRefName": base,
        "mergeCommit": {"oid": merge} if merge else None,
    }


def decidir(branches, prs, na_main=()):
    return limpar_branches.decidir(branches, prs, lambda sha: sha in na_main)


def test_squash_promovido_e_apagado():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="sq1")]
    assert decidir({"feat/1-x": "aaa"}, prs, na_main={"sq1"}) == {"feat/1-x": "aaa"}


def test_merge_commit_pela_ponta_da_branch():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="mc1")]
    assert decidir({"feat/1-x": "aaa"}, prs, na_main={"aaa"}) == {"feat/1-x": "aaa"}


def test_branch_sem_pr_mergeado_fica_mesmo_com_a_ponta_na_main():
    """Branch recém-criada (sem commit próprio) já tem a ponta na main, mas não foi promovida."""
    assert decidir({"feat/9-nova": "aaa"}, [], na_main={"aaa"}) == {}


def test_mergeada_em_staging_mas_ainda_nao_promovida_fica():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="sq1")]
    assert decidir({"feat/1-x": "aaa"}, prs, na_main=set()) == {}


def test_ponta_diferente_da_do_pr_mergeado_fica():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="sq1")]
    assert decidir({"feat/1-x": "nova"}, prs, na_main={"sq1"}) == {}


def test_pr_aberto_com_a_branch_fica_mesmo_promovida():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="sq1"), pr("OPEN", "feat/1-x", "aaa")]
    assert decidir({"feat/1-x": "aaa"}, prs, na_main={"sq1"}) == {}


def test_pr_empilhado_que_usa_a_branch_como_base_fica():
    prs = [pr("MERGED", "feat/1-x", "aaa", merge="sq1"), pr("OPEN", "feat/2-y", "bbb", base="feat/1-x")]
    assert decidir({"feat/1-x": "aaa", "feat/2-y": "bbb"}, prs, na_main={"sq1"}) == {}


def test_main_e_staging_nunca_saem():
    assert decidir({"main": "m", "staging": "s"}, [], na_main={"m", "s"}) == {}


def test_pr_fechado_sem_merge_fica():
    prs = [pr("CLOSED", "feat/1-x", "aaa")]
    assert decidir({"feat/1-x": "aaa"}, prs, na_main=set()) == {}


def _commit(repo: Path, nome: str) -> str:
    (repo / nome).write_text(nome, encoding="utf-8")
    git("add", nome, cwd=repo)
    git("commit", "-q", "-m", nome, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


def test_apaga_no_remoto_so_a_branch_promovida(tmp_path):
    remoto, clone = tmp_path / "remoto.git", tmp_path / "clone"
    git("init", "-q", "--bare", "-b", "main", str(remoto), cwd=tmp_path)
    git("clone", "-q", str(remoto), str(clone), cwd=tmp_path)
    _commit(clone, "base")
    git("push", "-q", "origin", "HEAD:main", cwd=clone)
    git("checkout", "-q", "-b", "feat/1-promovida", cwd=clone)
    _commit(clone, "a")
    git("push", "-q", "origin", "feat/1-promovida", cwd=clone)
    git("checkout", "-q", "main", cwd=clone)
    git("merge", "-q", "--no-ff", "-m", "release: tema", "feat/1-promovida", cwd=clone)
    git("push", "-q", "origin", "main", cwd=clone)
    git("checkout", "-q", "-b", "feat/2-em-andamento", "HEAD~1", cwd=clone)
    _commit(clone, "b")
    git("push", "-q", "origin", "feat/2-em-andamento", cwd=clone)
    git("checkout", "-q", "-b", "feat/3-sem-commit", "origin/main", cwd=clone)
    git("push", "-q", "origin", "feat/3-sem-commit", cwd=clone)
    git("fetch", "-q", "origin", cwd=clone)
    ponta = git("rev-parse", "origin/feat/1-promovida", cwd=clone)
    prs = [pr("MERGED", "feat/1-promovida", ponta, base="main", merge=git("rev-parse", "origin/main", cwd=clone))]

    ensaio = limpar_branches.limpar(clone, prs, apagar=False)
    assert set(ensaio) == {"feat/1-promovida"}
    assert "feat/1-promovida" in git("ls-remote", "--heads", "origin", cwd=clone)

    limpar_branches.limpar(clone, prs, apagar=True)
    restantes = git("ls-remote", "--heads", "origin", cwd=clone)
    assert "feat/1-promovida" not in restantes
    assert "feat/2-em-andamento" in restantes and "refs/heads/main" in restantes
    assert "feat/3-sem-commit" in restantes


def test_cli_roda_como_script(tmp_path):
    prs = tmp_path / "prs.json"
    prs.write_text("[]", encoding="utf-8")
    repo = tmp_path / "r"
    git("init", "-q", "-b", "main", str(repo), cwd=tmp_path)
    _commit(repo, "x")
    git("remote", "add", "origin", str(repo), cwd=repo)
    git("fetch", "-q", "origin", cwd=repo)
    script = Path(limpar_branches.__file__)
    out = subprocess.run(
        ["python3", str(script), "--prs", str(prs), "--repo", str(repo)], capture_output=True, text=True, check=True
    )
    assert "nenhuma branch promovida" in out.stdout
