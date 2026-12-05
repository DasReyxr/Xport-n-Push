"""Commit: git add de las rutas indicadas, commit y push opcional."""

import os
import subprocess

from .common import TaskError, run_cmd

DEFAULT_PATHS = ["README.md", "logfile/", "exports", "."]


def parse_paths(text):
    return [l.strip() for l in text.splitlines() if l.strip()]


def message_from_lines(lines):
    """Primera línea = asunto; el resto, bullets en el cuerpo."""
    msg = lines[0].strip()
    if len(lines) > 1:
        bullets = []
        for l in lines[1:]:
            body = l.lstrip()
            bullets.append(f"{l[: len(l) - len(body)]}- {body}")
        msg += "\n\n" + "\n".join(bullets)
    return msg


def run(project, opts, report, ctx):
    message = (opts.get("message") or "").strip()
    if not message:
        raise TaskError("El mensaje de commit está vacío")
    if not project.in_git_repo():
        raise TaskError("La carpeta del proyecto no está dentro de un repositorio git")

    wanted = opts.get("paths") or DEFAULT_PATHS
    paths = [p for p in wanted if (project.root / p).exists()]
    for p in wanted:
        if p not in paths:
            report.log(f"[commit] Se omite (no existe): {p}")
    if not paths:
        raise TaskError("Ninguna de las rutas a agregar existe")

    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # que falle en vez de colgarse
    git = ["git", "-C", str(project.root)]

    report.status("Commit: agregando archivos…")
    run_cmd(git + ["add", "--", *paths], report, env=env, tag="git")

    diff = subprocess.run(git + ["diff", "--cached", "--quiet", "--", *paths], env=env)
    if diff.returncode == 0:
        report.log("[commit] No hay cambios nuevos que commitear")
    elif diff.returncode == 1:
        report.status("Commit: creando commit…")
        # '-- paths' limita el commit a esas rutas, sin arrastrar otro contenido ya en stage
        run_cmd(git + ["commit", "-m", message, "--", *paths], report, env=env, tag="git")
    else:
        raise TaskError("git diff falló al comprobar los cambios")

    if opts.get("push"):
        report.status("Commit: haciendo push…")
        run_cmd(git + ["push"], report, env=env, timeout=180, tag="git")
