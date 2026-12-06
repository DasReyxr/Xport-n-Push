"""Punto de entrada: python -m kicad_workflow <carpeta_del_proyecto>"""

import sys
from pathlib import Path 
import os



def main():
    if len(sys.argv) != 2:
        print("Uso: python -m kicad_workflow <carpeta_del_proyecto>")
        return 2

    import customtkinter as ctk

    from .app import App
    from .config import Config
    from .project import Project, ProjectError

    try:
        project = Project.load(sys.argv[1])
    except ProjectError as e:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Workflow", str(e))
        return 1
    scale = float(os.environ.get("KICAD_WORKFLOW_SCALE", "1.3"))
    ctk.set_widget_scaling(scale)
    ctk.set_window_scaling(scale)

    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme(str(Path(__file__).with_name("theme.json")))
    App(project, Config(project.root)).mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
