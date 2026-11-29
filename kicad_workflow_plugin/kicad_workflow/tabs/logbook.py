"""(1) Logbook."""

import tkinter as tk

import customtkinter as ctk

from ..tasks import logbook as task
from .base import BaseTab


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
        self.body.grid_rowconfigure(1, weight=1)

        self.capture_var = tk.BooleanVar(value=self.state.get("capture", True))
        ctk.CTkCheckBox(
            self.body, text="Incluir captura 3D en la entrada", variable=self.capture_var
        ).grid(row=2, column=0, sticky="w", pady=(2, 0))

    def peek_lines(self):
        """Texto actual como lista de puntos (lo usa también la pestaña Commit)."""
        return task.parse_lines(self.text.get("1.0", "end"))

    def get_options(self):
        lines = self.peek_lines()
        if not lines:
            raise ValueError("Logbook: escribe al menos un comentario.")
        return {"lines": lines, "capture": bool(self.capture_var.get())}

    def run_task(self, project, opts, report, ctx):
        return task.run(project, opts, report, ctx)

    def on_success(self):
        self.text.delete("1.0", "end")  # la entrada ya quedó en el README

    def focus(self):
        self.text.focus_set()

    def save_state(self):
        super().save_state()
        self.state["capture"] = bool(self.capture_var.get())
