"""(1) Logbook."""

import tkinter as tk

import customtkinter as ctk

from ..tasks import logbook as task
from .base import BaseTab

IMAGE_OPTIONS = [  # (clave, texto, valor por defecto)
    ("top", "PCB superior", True),
    ("bottom", "PCB inferior", True),
    ("schematic", "Esquemático", False),
]

class LogbookTab(BaseTab):
    key = "logbook"
    title = "Logbook"
    label = "Logbook"

    def build(self):
        ctk.CTkLabel(
            self.body, anchor="w",
            text="¿Qué se hizo en esta PCB? (una línea = un punto)",
        ).grid(row=0, column=0, sticky="ew")
        
        self.text = ctk.CTkTextbox(self.body, height=170, wrap="word")
        self.text.grid(row=1, column=0, sticky="nsew", pady=6)
        self.app.setup_textbox(self.text)

        ctk.CTkLabel(self.body, text="Imágenes a incluir:", anchor="w").grid(
            row=2, column=0, sticky="w", pady=(4, 0)
        )
        options = ctk.CTkFrame(self.body, fg_color="transparent")
        options.grid(row=3, column=0, sticky="w")
        self.image_vars = {}
        for i, (key, text, default) in enumerate(IMAGE_OPTIONS):
            var = tk.BooleanVar(value=self.state.get(key, default))
            self.image_vars[key] = var
            ctk.CTkCheckBox(options, text=text, variable=var).grid(row=0, column=i, padx=(0, 18))
        self.body.grid_rowconfigure(1, weight=1)


    def peek_lines(self):
        """Texto actual como lista de puntos (lo usa también la pestaña Commit)."""
        return task.parse_lines(self.text.get("1.0", "end"))

    def get_options(self):
        lines = self.peek_lines()
        if not lines:
            raise ValueError("Logbook: escribe al menos un comentario.")
        return {"lines": lines, **{k: bool(v.get()) for k, v in self.image_vars.items()}}

    def run_task(self, project, opts, report, ctx):
        return task.run(project, opts, report, ctx)

    def on_success(self):
        self.text.delete("1.0", "end")  # la entrada ya quedó en el README

    def focus(self):
        self.text.focus_set()

    def save_state(self):
        for k, v in self.image_vars.items():
            self.state[k] = bool(v.get())
