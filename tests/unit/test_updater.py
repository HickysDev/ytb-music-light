"""Atualização pelo git, com repositórios de verdade em pastas temporárias (servidor + dois "computadores")."""
import subprocess
from pathlib import Path

import pytest

from ytmusic_leve import updater


def run(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def commit(repo: Path, name: str, text: str, msg: str):
    (repo / name).write_text(text, encoding="utf-8")
    run(repo, "add", "-A")
    run(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", msg)


@pytest.fixture
def trio(tmp_path):
    """server (bare), work (o computador do trabalho) e home (casa), já sincronizados."""
    server, work, home = tmp_path / "server.git", tmp_path / "work", tmp_path / "home"
    run(tmp_path, "init", "--bare", "-b", "main", str(server))
    run(tmp_path, "clone", str(server), str(work))
    commit(work, "app.py", "v1", "primeira versão")
    run(work, "push", "-u", "origin", "HEAD:main")
    run(tmp_path, "clone", str(server), str(home))
    return work, home


def test_already_up_to_date(trio):
    _, home = trio
    r = updater.update(root=home)
    assert r.ok and not r.updated and "mais recente" in r.message


def test_pulls_new_commits_from_the_other_computer(trio):
    work, home = trio
    commit(work, "app.py", "v2", "ajusta o login")
    commit(work, "novo.txt", "x", "arquivo novo")
    run(work, "push")
    assert updater.status(root=home).behind == 2
    r = updater.update(root=home)
    assert r.ok and r.updated and r.commits == ["arquivo novo", "ajusta o login"]
    assert (home / "app.py").read_text(encoding="utf-8") == "v2" and updater.status(root=home).behind == 0


def test_stops_when_there_are_unsaved_local_changes(trio):
    work, home = trio
    commit(work, "app.py", "v2", "mudança")
    run(work, "push")
    (home / "app.py").write_text("minha edição", encoding="utf-8")
    r = updater.update(root=home)
    assert not r.ok and "app.py" in r.message and "não foram salvas" in r.message
    assert (home / "app.py").read_text(encoding="utf-8") == "minha edição"     # nada foi perdido


def test_stash_option_keeps_local_changes(trio):
    work, home = trio
    commit(work, "outro.txt", "y", "outro arquivo")
    run(work, "push")
    (home / "app.py").write_text("minha edição", encoding="utf-8")
    r = updater.update(stash=True, root=home)
    assert r.ok and r.updated
    assert (home / "outro.txt").exists() and (home / "app.py").read_text(encoding="utf-8") == "minha edição"


def test_diverged_history_stops(trio):
    work, home = trio
    commit(work, "a.txt", "1", "no trabalho")
    run(work, "push")
    commit(home, "b.txt", "2", "em casa, ainda não enviado")
    r = updater.update(root=home)
    assert not r.ok and "dois lados" in r.message.lower() and not (home / "a.txt").exists()


def test_local_commits_only_says_up_to_date_and_warns_to_push(trio):
    _, home = trio
    commit(home, "c.txt", "3", "só aqui")
    r = updater.update(root=home)
    assert r.ok and "git push" in r.message


def test_installs_requirements_only_when_they_changed(trio):
    work, home = trio
    calls = []
    commit(work, "x.txt", "1", "sem dependências")
    run(work, "push")
    updater.update(root=home, install=lambda root: calls.append(root))
    assert calls == []
    commit(work, "requirements.txt", "psutil\n", "nova dependência")
    run(work, "push")
    r = updater.update(root=home, install=lambda root: calls.append(root) or True)
    assert len(calls) == 1 and r.deps_installed


def test_available_false_outside_git_and_when_frozen(tmp_path, monkeypatch):
    assert not updater.available(tmp_path)
    monkeypatch.setattr(updater.sys, "frozen", True, raising=False)
    assert not updater.available()


def test_cli_verify_and_update(trio, monkeypatch, capsys):
    work, home = trio
    commit(work, "app.py", "v9", "novidade")
    run(work, "push")
    monkeypatch.setattr(updater, "ROOT", home)
    assert updater.main(["--verificar"]) == 0
    assert "1 novidade" in capsys.readouterr().out
    assert updater.main([]) == 0
    out = capsys.readouterr().out
    assert "novidade" in out and "Feche e abra" in out
