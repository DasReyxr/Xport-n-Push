"""Logbook: captura 3D con timestamp + entrada al inicio del README."""

import re
from datetime import datetime
from pathlib import Path


from .common import TaskError, export_pcb_2d, export_schematic_svg

IMAGE_KEYS = ("top", "bottom", "schematic")  # orden en el README
TABLE_COLUMNS = [  # (clave, encabezado, alt) en el orden en que salen las columnas
    ("schematic", "Schematic Render", "KiCad schematic"),
    ("top", "Top Copper", "Top Copper"),
    ("bottom", "Bottom Copper", "Bottom copper routing"),
]
IMAGE_WIDTH = 280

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

def images_table(images):
    """Tabla HTML con una columna por imagen elegida (sin líneas en blanco dentro)."""
    files = dict(images)
    cols = [(k, head, alt) for k, head, alt in TABLE_COLUMNS if k in files]
    if not cols:
        return ""
    out = "<table>\n  <tr>\n"
    for _, head, _ in cols:
        out += f'    <th align="center">{head}</th>\n'
    out += "  </tr>\n  <tr>\n"
    for key, _, alt in cols:
        out += (
            '    <td align="center">\n'
            f'      <img src="logfile/{files[key]}" width="{IMAGE_WIDTH}" alt="{alt}">\n'
            "    </td>\n"
        )
    out += "  </tr>\n</table>\n"
    return out


def format_entry(now, lines, images=None):
    """images: lista de (clave, archivo), p. ej. [("top", "..._top.svg")]."""
    entry = f"# {now.strftime('%m-%d-%y - %H:%M')}\n"
    for i, line in enumerate(lines):
        indent, body = split_indent(line)
        if i == 0:
            indent = ""  # un primer punto sangrado se vería como bloque de código
        entry += f"{indent}- {body}\n"
    table = images_table(images)
    if table:
        entry += "\n" + table  # línea en blanco: la tabla no se pega a la lista
    return entry + "\n"



def _unique_stem(logdir, now):
    base = now.strftime("%m-%d-%y_%H%M")
    stem, n = base, 2
    while any((logdir / f"{stem}_{k}.svg").exists() for k in IMAGE_KEYS):
        stem, n = f"{base}-{n}", n + 1
    return stem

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
    wanted = [k for k in IMAGE_KEYS if opts.get(k)]
    images = []
    if wanted:
        stem = _unique_stem(project.logdir, now)
        report.status("Logbook: exportando imágenes…")
        for key in wanted:
            name = f"{stem}_{key}.svg"
            dest = project.logdir / name
            if key == "schematic":
                export_schematic_svg(project, dest, report, ctx, tag="logbook-sch")
            else:
                export_pcb_2d(project, dest, report, ctx, side=key, mirror=False,
                              tag=f"logbook-{key}")
            images.append((key, name))
    else:
        report.log("[logbook] Sin imágenes: no hay ninguna casilla marcada")

    report.status("Logbook: escribiendo README…")
    prepend_to_readme(project.readme, format_entry(now, lines, images))
    report.log(f"[logbook] Entrada agregada a {project.readme.name}")