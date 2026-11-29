"""Logbook: captura 3D con timestamp + entrada al inicio del README."""

import re
from datetime import datetime
from pathlib import Path


from .common import TaskError, render_3d, export_pcb_2d

_BULLET = re.compile(r"^[-*]\s+")


def split_indent(line):
    body = line.lstrip()
    return line[: len(line) - len(body)], body


def parse_lines(text):
    """Una línea = un punto. Quita el '- ' o '* ' inicial y conserva la sangría
    (Shift+Tab) para que salgan como sub-bullets."""
    out = []
    for raw in text.splitlines():
        indent, body = split_indent(raw.rstrip())
        body = _BULLET.sub("", body)
        if body:
            out.append(indent + body)
    return out


def format_entry(now, lines, png_name=None):
    entry = f"# {now.strftime('%m-%d-%y - %H:%M')}\n"
    for i, line in enumerate(lines):
        indent, body = split_indent(line)
        if i == 0:
            indent = ""  # un primer punto sangrado se vería como bloque de código
        entry += f"{indent}- {body}\n"
    if png_name:
        # La línea en blanco evita que Markdown pegue la imagen al último bullet
        entry += f"\n![{now.strftime('%m-%d')}](logfile/{png_name})\n"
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
    img_name = None
    if opts.get("capture", True):
        # Si _unique_png_name devuelve algo como '11-29-26_1126.png', cámbiale la extensión a .svg
        img_name = Path(_unique_png_name(project.logdir, now)).with_suffix(".svg").name
        report.status("Logbook: exportando vista 2D del PCB…")
        export_pcb_2d(project, project.logdir / img_name, report, ctx, side="top", tag="logbook")
        #render_3d(project, project.logdir / png_name, report, ctx, tag="logbook")

    report.status("Logbook: escribiendo README…")
    prepend_to_readme(project.readme, format_entry(now, lines, img_name))
    report.log(f"[logbook] Entrada agregada a {project.readme.name}")
