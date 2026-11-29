"""(2) Exportar."""

import tkinter as tk

import customtkinter as ctk

from ..tasks import export as task
from .base import BaseTab

OUTPUTS = [
    ("sch_svg", "Esquemático SVG"),
    ("sch_png", "Esquemático PNG"),
    ("sch_pdf", "Esquemático PDF"),
    ("pcb_3d", "PCB 3D (PNG)"),
    ("pcb_svg", "PCB top/bottom SVG"),
    ("pcb_pdf", "PCB top/bottom PDF"),
]


class ExportTab(BaseTab):
    key = "export"
    title = "Exportar"
    label = "Exportar"

    def build(self):
        ctk.CTkLabel(
            self.body, anchor="w", justify="left",
            text="Salidas finales en exports/ con nombre fijo (se sobrescriben, sin timestamp):",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))

        self.vars = {}
        for i, (key, text) in enumerate(OUTPUTS):
            var = tk.BooleanVar(value=self.state.get(key, task.DEFAULTS[key]))
            self.vars[key] = var
            ctk.CTkCheckBox(self.body, text=text, variable=var).grid(
                row=1 + i // 2, column=i % 2, sticky="w", padx=(0, 20), pady=4
            )

        row = 1 + (len(OUTPUTS) + 1) // 2
        ctk.CTkLabel(self.body, text="Calidad del render 3D:", anchor="w").grid(
            row=row, column=0, sticky="w", pady=(10, 0)
        )
        self.quality_var = tk.StringVar(value=self.state.get("quality", task.DEFAULTS["quality"]))
        ctk.CTkOptionMenu(
            self.body, values=["high", "basic"], variable=self.quality_var, width=110
        ).grid(row=row, column=1, sticky="w", pady=(10, 0))

    def get_options(self):
        opts = {k: bool(v.get()) for k, v in self.vars.items()}
        if not any(opts.values()):
            raise ValueError("Exportar: marca al menos una salida.")
        opts["quality"] = self.quality_var.get()
        return opts

    def run_task(self, project, opts, report, ctx):
        return task.run(project, opts, report, ctx)

    def save_state(self):
        super().save_state()
        for k, v in self.vars.items():
            self.state[k] = bool(v.get())
        self.state["quality"] = self.quality_var.get()
