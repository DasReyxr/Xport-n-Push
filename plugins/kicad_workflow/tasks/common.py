"""Utilidades compartidas por las tareas."""

import shlex
import shutil
import subprocess
import re
from pathlib import Path
import tempfile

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






def export_pcb_2d(project, dest, report, ctx, side="top", target_width_px=1200, tag="", mirror=None):
    """Exporta la vista 2D del PCB en SVG ajustada a un ancho estándar en píxeles.

    mirror=None conserva el comportamiento anterior (la cara bottom sale en espejo,
    como en Xport); el Logbook pasa mirror=False para verla tal cual desde arriba.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if mirror is None:
        mirror = side == "bottom"

    # El espejo forma parte de la clave: si no, Exportar reutilizaría el SVG sin espejo del Logbook
    cache_key = f"pcb_svg_{side}_{'mirror' if mirror else 'plain'}"
    cached = ctx.get(cache_key)
    if cached and Path(cached).is_file():
        report.log(f"[{tag or 'PCB'}] Reutilizando SVG ({side}) ya generado")
        shutil.copyfile(cached, dest)
        return dest

    layers = (
        "F.Cu,F.Mask,F.Silkscreen,Edge.Cuts"
        if side == "top"
        else "B.Cu,B.Mask,B.Silkscreen,Edge.Cuts"
    )
    cmd = [
        KICAD_CLI, "pcb", "export", "svg",
        "-o", dest,
        "--layers", layers,
        "--mode-single",
        "--page-size-mode", "2",
        "--exclude-drawing-sheet",
        "--check-zones",
    ]
    if mirror:
        cmd.append("--mirror")
    cmd.append(project.pcb)

    run_cmd(cmd, report, timeout=300, tag=tag)
    if not dest.is_file():
        raise TaskError(f"kicad-cli no generó el SVG del PCB: {dest}")

    # Normaliza el tamaño del SVG a un ancho estándar manteniendo la proporción
    svg_text = dest.read_text(encoding="utf-8")
    vb = re.search(r'viewBox="[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)"', svg_text)
    if vb:
        w, h = float(vb.group(1)), float(vb.group(2))
        target_height_px = round(target_width_px * (h / w))
        svg_text = re.sub(r'width="[^"]+"', f'width="{target_width_px}px"', svg_text, count=1)
        svg_text = re.sub(r'height="[^"]+"', f'height="{target_height_px}px"', svg_text, count=1)
        dest.write_text(svg_text, encoding="utf-8")

    ctx[cache_key] = str(dest)
    return dest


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


def _normalize_svg_width(path, target_width_px):
    """Ajusta width/height del <svg> raíz a un ancho en px, manteniendo la proporción."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"<svg\b[^>]*>", text)
    if not m:
        return
    head = m.group(0)
    vb = re.search(r'viewBox="[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)"', head)
    if not vb:
        return
    w, h = float(vb.group(1)), float(vb.group(2))
    new_head = re.sub(r'(?<![-\w])width="[^"]+"', f'width="{target_width_px}px"', head, count=1)
    new_head = re.sub(r'(?<![-\w])height="[^"]+"', f'height="{round(target_width_px * h / w)}px"', new_head, count=1)
    path.write_text(text.replace(head, new_head, 1), encoding="utf-8")


def export_schematic_svg(project, dest, report, ctx, target_width_px=1200, tag=""):
    """Esquemático raíz en SVG (mismo comando que Xport), con el ancho normalizado."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    cached = ctx.get("sch_svg")
    if cached and Path(cached).is_file():
        report.log(f"[{tag or 'sch'}] Reutilizando SVG del esquemático ya generado")
        shutil.copyfile(cached, dest)
        return dest
    if not project.sch.is_file():
        raise TaskError(f"Esquemático no encontrado: {project.sch}")

    tmp = Path(tempfile.mkdtemp(prefix="_sch_"))
    try:
        run_cmd([KICAD_CLI, "sch", "export", "svg", "-o", tmp, "--theme", "default", project.sch],
                report, timeout=300, tag=tag)
        svg = tmp / f"{project.sch.stem}.svg"
        if not svg.is_file():
            found = sorted(tmp.glob("*.svg"))
            if not found:
                raise TaskError("kicad-cli no generó el SVG del esquemático")
            svg = found[0]
        shutil.move(str(svg), str(dest))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    _normalize_svg_width(dest, target_width_px)
    ctx["sch_svg"] = str(dest)
    return dest