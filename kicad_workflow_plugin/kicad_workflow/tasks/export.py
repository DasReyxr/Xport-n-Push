"""Exportar: archivos finales con nombre fijo (sin timestamp) en exports/."""

import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .common import KICAD_CLI, TaskError, render_3d, run_cmd

TOP_LAYERS = "F.Cu,F.Mask,F.Silkscreen,Edge.Cuts"
BOTTOM_LAYERS = "B.Cu,B.Mask,B.Silkscreen,Edge.Cuts"
MAX_WORKERS = 3

DEFAULTS = {
    "sch_svg": True, "sch_png": True, "sch_pdf": True,
    "pcb_3d": True, "pcb_svg": True, "pcb_pdf": True,
    "quality": "high",
}


def _need(path, what):
    if not Path(path).is_file():
        raise TaskError(f"{what} no encontrado: {path}")


def _step_3d(p, o, rep, ctx):
    _need(p.pcb, "PCB")
    render_3d(p, p.exports / "PCB_3D.png", rep, ctx, quality=o["quality"], tag="3D")


def _step_schematic(p, o, rep, ctx):
    _need(p.sch, "Esquemático")
    tmp = Path(tempfile.mkdtemp(prefix="_sch_", dir=p.exports))
    try:
        run_cmd([KICAD_CLI, "sch", "export", "svg", "-o", tmp, "--theme", "default", p.sch],
                rep, tag="sch")
        svg = tmp / f"{p.sch.stem}.svg"
        if not svg.is_file():
            found = sorted(tmp.glob("*.svg"))
            if not found:
                raise TaskError("kicad-cli no generó el SVG del esquemático")
            svg = found[0]
        if o["sch_png"]:
            run_cmd(["inkscape", svg, "--export-filename", p.exports / "PCB_schematic.png",
                     "--export-width=4000"], rep, tag="sch")
        if o["sch_svg"]:
            shutil.move(str(svg), str(p.exports / "PCB_schematic.svg"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _step_sch_pdf(p, o, rep, ctx):
    _need(p.sch, "Esquemático")
    run_cmd([KICAD_CLI, "sch", "export", "pdf", "-o", p.exports / "PCB_schematic.pdf", p.sch],
            rep, tag="sch-pdf")


def _step_pcb(kind, side):
    def step(p, o, rep, ctx):
        _need(p.pcb, "PCB")
        layers = TOP_LAYERS if side == "top" else BOTTOM_LAYERS
        out = p.exports / f"PCB_{side}.{kind}"
        cmd = [KICAD_CLI, "pcb", "export", kind, "-o", out, "--layers", layers, "--mode-single"]
        if kind == "svg":
            cmd += ["--fit-page-to-board", "--exclude-drawing-sheet"]
        if side == "bottom":
            cmd.append("--mirror")
        if kind == "svg":
            cmd.append("--check-zones")
        cmd.append(p.pcb)
        run_cmd(cmd, rep, tag=f"{side}-{kind}")
    return step


def build_steps(o):
    steps = []
    if o["pcb_3d"]:  # el más lento va primero para que se solape con los demás
        steps.append(("PCB 3D (PNG)", _step_3d))
    if o["sch_svg"] or o["sch_png"]:
        steps.append(("Esquemático (SVG/PNG)", _step_schematic))
    if o["sch_pdf"]:
        steps.append(("Esquemático (PDF)", _step_sch_pdf))
    for kind, flag in (("svg", "pcb_svg"), ("pdf", "pcb_pdf")):
        if o[flag]:
            for side in ("top", "bottom"):
                steps.append((f"PCB {side} ({kind.upper()})", _step_pcb(kind, side)))
    return steps


def run(project, opts, report, ctx):
    o = {**DEFAULTS, **opts}
    steps = build_steps(o)
    if not steps:
        raise TaskError("Exportar: no hay salidas seleccionadas")
    project.exports.mkdir(parents=True, exist_ok=True)

    total, done, errors = len(steps), 0, []
    report.progress(0.0)
    report.status(f"Exportar: 0/{total}")
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(fn, project, o, report, ctx): label for label, fn in steps}
        for fut in as_completed(futures):
            label = futures[fut]
            try:
                fut.result()
                report.log(f"✔ {label}")
            except Exception as e:
                errors.append(f"{label}: {e}")
                report.log(f"✘ {label}: {e}")
            done += 1
            report.progress(done / total)
            report.status(f"Exportar: {done}/{total}")

    if errors:
        raise TaskError("Fallaron " + str(len(errors)) + " exportaciones:\n" + "\n".join(errors))
