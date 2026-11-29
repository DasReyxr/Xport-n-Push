"""Utilidades compartidas por las tareas."""

import shlex
import shutil
import subprocess
from pathlib import Path

KICAD_CLI = "kicad-cli"


class TaskError(Exception):
    """Fallo esperado de una tarea; el mensaje se muestra al usuario."""


def run_cmd(cmd, report, *, cwd=None, env=None, timeout=None, tag=""):
    prefix = f"[{tag}] " if tag else ""
    cmd = [str(c) for c in cmd]
    report.log(prefix + "$ " + " ".join(shlex.quote(c) for c in cmd))
    try:
        r = subprocess.run(
            cmd, cwd=cwd, env=env, timeout=timeout, text=True, capture_output=True
        )
    except FileNotFoundError:
        raise TaskError(f"No se encontró el comando '{cmd[0]}'. ¿Está instalado y en el PATH?")
    except subprocess.TimeoutExpired:
        raise TaskError(f"'{cmd[0]}' tardó más de {timeout} s y se canceló")
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if out:
        report.log(prefix + out)
    if r.returncode != 0:
        detail = out.splitlines()[-1] if out else ""
        raise TaskError(f"'{cmd[0]}' terminó con código {r.returncode}. {detail}".strip())
    return r


def render_3d(project, dest, report, ctx, quality="high", tag=""):
    """Render 3D con los parámetros de Xport.py.

    Si en esta misma ejecución ya se renderizó (ctx), copia ese resultado
    en lugar de volver a renderizar: es la parte más lenta.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    cached = ctx.get("render3d")
    if cached and Path(cached).is_file():
        report.log(f"[{tag or '3D'}] Reutilizando el render 3D ya generado en esta ejecución")
        shutil.copyfile(cached, dest)
        return dest

    run_cmd(
        [
            KICAD_CLI, "pcb", "render",
            "-o", dest,
            "--width", "3000",
            "--height", "2000",
            "--quality", quality,
            "--preset", "follow_pcb_editor",
            "--rotate", "-45,0,45",
            "--zoom", "0.7",
            "--perspective",
            "--floor",
            project.pcb,
        ],
        report, timeout=900, tag=tag,
    )
    if not dest.is_file():
        raise TaskError(f"kicad-cli no generó el render: {dest}")
    ctx["render3d"] = str(dest)
    return dest
