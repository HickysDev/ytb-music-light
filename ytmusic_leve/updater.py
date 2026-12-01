"""Atualização pelo git: serve para usar o app em dois computadores (trabalho e casa). Quem edita num lugar envia
(`git push`); no outro, esta ferramenta puxa (`git pull`) e instala as dependências novas, se houver.

Uso pelo terminal:  python -m ytmusic_leve.updater [--verificar] [--guardar]
Também é usada pelo botão "Atualizar" das Configurações e pelo Atualizar.bat.

Segurança: nunca perde trabalho. Com alterações locais não salvas no git ela PARA (ou, com --guardar, guarda e devolve
no fim); se os dois lados mudaram (divergência) ela PARA e explica. Só puxa se o avanço for "limpo" (--ff-only)."""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW: sem piscar console quando chamado pelo app


@dataclass
class Status:
    ok: bool = True
    error: str = ""
    branch: str = ""
    behind: int = 0                       # commits do servidor que ainda não estão aqui
    ahead: int = 0                        # commits daqui que ainda não foram enviados
    dirty: list[str] = field(default_factory=list)   # arquivos versionados com alteração não salva no git


@dataclass
class Result:
    ok: bool
    message: str
    commits: list[str] = field(default_factory=list)   # títulos das novidades puxadas
    deps_installed: bool = False
    updated: bool = False                              # puxou algo (o app precisa reiniciar)


def git(*args: str, cwd: Path | None = None, timeout: int = 90) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=NO_WINDOW)


def available(root: Path | None = None) -> bool:
    """Só faz sentido numa cópia do código com git (não no .exe empacotado)."""
    if getattr(sys, "frozen", False):
        return False
    try:
        r = git("rev-parse", "--is-inside-work-tree", cwd=root, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def status(fetch: bool = True, root: Path | None = None) -> Status:
    st = Status()
    try:
        if fetch:
            r = git("fetch", "--quiet", cwd=root, timeout=60)
            if r.returncode != 0:
                return Status(ok=False, error="Não consegui falar com o GitHub (sem internet ou sem acesso).")
        st.branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=root).stdout.strip()
        counts = git("rev-list", "--left-right", "--count", "HEAD...@{u}", cwd=root)
        if counts.returncode != 0:
            return Status(ok=False, error="Esta cópia não está ligada a um servidor (branch sem upstream).")
        ahead, behind = counts.stdout.split()
        st.ahead, st.behind = int(ahead), int(behind)
        st.dirty = [ln[3:] for ln in git("status", "--porcelain", "--untracked-files=no", cwd=root).stdout.splitlines()]
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return Status(ok=False, error=f"Falha ao consultar o git: {type(e).__name__}")
    return st


def install_requirements(root: Path | None = None) -> bool:
    req = (root or ROOT) / "requirements.txt"
    if not req.is_file():
        return False
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(req), "--disable-pip-version-check"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                       creationflags=NO_WINDOW)
    return r.returncode == 0


def update(stash: bool = False, root: Path | None = None, install=install_requirements) -> Result:
    st = status(True, root)
    if not st.ok:
        return Result(False, st.error)
    if st.behind == 0:
        extra = f" Você tem {st.ahead} alteração(ões) ainda não enviada(s) (git push)." if st.ahead else ""
        return Result(True, "Já está na versão mais recente." + extra)
    if st.ahead:
        return Result(False, f"Os dois lados mudaram: aqui há {st.ahead} alteração(ões) não enviada(s) e no servidor há "
                             f"{st.behind} nova(s). Envie (git push) ou mescle (git pull --rebase) antes.")
    stashed = False
    if st.dirty:
        if not stash:
            lista = ", ".join(st.dirty[:6]) + ("…" if len(st.dirty) > 6 else "")
            return Result(False, f"Há alterações aqui que ainda não foram salvas no git ({lista}). Salve (commit) ou use "
                                 "--guardar para guardá-las e devolvê-las depois da atualização.")
        r = git("stash", "push", "-m", "atualizacao-automatica", cwd=root)
        if r.returncode != 0:
            return Result(False, "Não consegui guardar suas alterações: " + (r.stderr.strip() or r.stdout.strip())[:200])
        stashed = True
    old = git("rev-parse", "HEAD", cwd=root).stdout.strip()
    pull = git("pull", "--ff-only", "--quiet", cwd=root, timeout=300)
    if pull.returncode != 0:
        if stashed:
            git("stash", "pop", cwd=root)
        return Result(False, "O git recusou a atualização: " + (pull.stderr.strip() or pull.stdout.strip())[:300])
    new = git("rev-parse", "HEAD", cwd=root).stdout.strip()
    commits = [ln for ln in git("log", "--format=%s", f"{old}..{new}", cwd=root).stdout.splitlines() if ln]
    changed = set(git("diff", "--name-only", old, new, cwd=root).stdout.splitlines())
    deps = False
    if "requirements.txt" in changed:
        deps = bool(install(root))
    msg = f"Atualizado: {len(commits)} novidade(s)."
    if "requirements.txt" in changed and not deps:
        msg += " Atenção: não consegui instalar as dependências novas (rode: pip install -r requirements.txt)."
    if stashed:
        pop = git("stash", "pop", cwd=root)
        if pop.returncode != 0:
            msg += " Suas alterações guardadas conflitaram com as novidades: estão no stash (git stash list)."
    return Result(True, msg, commits, deps, updated=True)


def restart_command() -> tuple[str, list[str]]:
    """Programa e argumentos para abrir o app de novo (depois de fechar este)."""
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return str(exe), []
    pyw = exe.with_name("pythonw.exe")
    return str(pyw if pyw.exists() else exe), ["-m", "ytmusic_leve"]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    if not available():
        print("Esta pasta não é uma cópia do código com git (ou o git não está instalado).")
        return 2
    if "--verificar" in argv:
        st = status(True)
        if not st.ok:
            print(st.error)
            return 2
        print(f"Branch {st.branch}: {st.behind} novidade(s) no servidor, {st.ahead} para enviar"
              + (f", {len(st.dirty)} arquivo(s) alterado(s) sem salvar" if st.dirty else "") + ".")
        return 0
    res = update(stash="--guardar" in argv)
    print(res.message)
    for c in res.commits[:15]:
        print("  •", c)
    if res.updated:
        print("Feche e abra o app de novo para usar a versão nova.")
    return 0 if res.ok else 1


if __name__ == "__main__":
    sys.exit(main())
