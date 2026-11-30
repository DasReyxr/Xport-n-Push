"""Plugin de KiCad: un botón que abre la ventana de Workflow como proceso aparte."""

import os
import shutil
import subprocess
import traceback
from pathlib import Path

import pcbnew
import wx

HERE = Path(__file__).resolve().parent
LOG = Path.home() / ".cache" / "kicad_workflow.log"

INSTALL_HELP = (
    "No encontré un Python con tkinter y customtkinter.\n\n"
    "Instalación (Debian/Ubuntu):\n"
    "  sudo apt install python3-tk python3-venv\n"
    "  python3 -m venv ~/.venvs/kicad-workflow\n"
    "  ~/.venvs/kicad-workflow/bin/pip install customtkinter\n\n"
    "O define la variable KICAD_WORKFLOW_PYTHON con la ruta de tu intérprete."
)


def _clean_env():
    # Evita que el entorno de KiCad rompa el Python externo
    return {k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")}


def _candidates():
    env = os.environ.get("KICAD_WORKFLOW_PYTHON")
    if env:
        yield env1
    venv = Path.home() / ".venvs" / "kicad-workflow"
    yield str(venv / "bin" / "python")
    yield str(venv / "Scripts" / "python.exe")
    yield "python3"
    yield "python"


def _find_python():
    for cand in _candidates():
        exe = shutil.which(cand)
        if not exe:
            continue
        try:
            r = subprocess.run(
                [exe, "-c", "import tkinter, customtkinter"],
                capture_output=True, env=_clean_env(), timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            return exe
    return None


class WorkflowPlugin(pcbnew.ActionPlugin):
    def defaults(self):
        self.name = "Xport n Push"
        self.category = "Export / Git"
        self.description = "Logbook, exportación y commit desde una sola ventana"
        self.show_toolbar_button = True
        
        here = Path(__file__).resolve().parent
        for candidate in (
            here.parent / "resources" / "icon.png",                         # Local: repo/resources/icon.png
            here.parent.parent / "resources" / here.name / "icon.png",      # PCM: 3rdparty/resources/<id>/icon.png
        ):
            if candidate.is_file():
                self.icon_file_name = str(candidate)
                break

    def Run(self):
        try:
            board = pcbnew.GetBoard()
            fname = board.GetFileName() if board else ""
            if not fname:
                wx.MessageBox("Guarda el PCB primero (Ctrl+S).", "Workflow")
                return

            python = _find_python()
            if not python:
                wx.MessageBox(INSTALL_HELP, "Workflow: falta instalar")
                return

            LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as log:
                # Popen no espera: KiCad queda libre mientras la ventana está abierta
                subprocess.Popen(
                    [python, "-m", "kicad_workflow", os.path.dirname(fname)],
                    cwd=str(HERE), env=_clean_env(),
                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                )
        except Exception:
            wx.MessageBox(traceback.format_exc(), "Error en Workflow")
