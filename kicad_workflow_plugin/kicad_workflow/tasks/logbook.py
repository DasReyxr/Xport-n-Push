"""Logbook: captura 3D con timestamp + entrada al inicio del README."""

import re
from datetime import datetime

from .common import TaskError, render_3d

_BULLET = re.compile(r"^[-*]\s+")


def parse_lines(text):
    """Una línea = un punto. Quita el '- ' o '* ' inicial si lo escribieron."""
    lines = [_BULLET.sub("", l.strip()) for l in text.splitlines()]
    return [l for l in lines if l]


def format_entry(now, lines, png_name=None):
    entry = f"# {now.strftime('%m-%d-%y - %H:%M')}\n"
    entry += "\n".join(f"- {l}" for l in lines) + "\n"
    if png_name:
        # La línea en blanco evita que Markdown pegue la imagen al último bullet
        entry += f"\n![{now.strftime('%m-%d')}](design/logfile/{png_name})\n"
    return entry + "\n"


def prepend_to_readme(readme, entry):
    """Lo más nuevo arriba: la entrada va al inicio del archivo."""
    old = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    readme.write_text(entry + old.lstrip("\n"), encoding="utf-8")


def _unique_png_name(logdir, now):
    base = now.strftime("%m-%d-%y_%H%M")
    name, n = f"{base}.png", 2
    while (logdir / name).exists():
        name, n = f"{base}-{n}.png", n + 1
    return name


def run(project, opts, report, ctx):
    lines = opts.get("lines") or []
    if not lines:
        raise TaskError("El Logbook está vacío")

    now = datetime.now()
    png_name = None
    if opts.get("capture", True):
        png_name = _unique_png_name(project.logdir, now)
        report.status("Logbook: renderizando captura 3D…")
        render_3d(project, project.logdir / png_name, report, ctx, tag="logbook")

    report.status("Logbook: escribiendo README…")
    prepend_to_readme(project.readme, format_entry(now, lines, png_name))
    report.log(f"[logbook] Entrada agregada a {project.readme.name}")
