"""(3) Commit."""

import tkinter as tk

import customtkinter as ctk

from ..tasks import commit as task
from .base import BaseTab


class CommitTab(BaseTab):
    key = "commit"
    title = "Commit"
    label = "Commit"

    def build(self):
        row = 0
        if not self.project.in_git_repo():
            ctk.CTkLabel(
                self.body, anchor="w", text_color="#d9534f",
                text="⚠ La carpeta no está dentro de un repositorio git.",
            ).grid(row=row, column=0, sticky="ew", pady=(0, 6))
            row += 1

        self.use_logbook_var = tk.BooleanVar(value=self.state.get("use_logbook", True))
        ctk.CTkCheckBox(
            self.body, text="Usar el texto del Logbook como mensaje (si tiene texto)",
            variable=self.use_logbook_var,
        ).grid(row=row, column=0, sticky="w")

        ctk.CTkLabel(self.body, text="Mensaje de commit:", anchor="w").grid(
            row=row + 1, column=0, sticky="ew", pady=(8, 0)
        )
        self.message = ctk.CTkTextbox(self.body, height=70, wrap="word")
        self.message.grid(row=row + 2, column=0, sticky="ew", pady=4)
        self.app.setup_textbox(self.message)
        self.message.insert("1.0", self.state.get("message", ""))

        ctk.CTkLabel(
            self.body, anchor="w",
            text="Rutas a agregar (una por línea, relativas al proyecto):",
        ).grid(row=row + 3, column=0, sticky="ew", pady=(8, 0))
        self.paths = ctk.CTkTextbox(self.body, height=70, wrap="none")
        self.paths.grid(row=row + 4, column=0, sticky="ew", pady=4)
        self.app.setup_textbox(self.paths)
        self.paths.insert("1.0", self.state.get("paths", "\n".join(task.DEFAULT_PATHS)))

        self.push_var = tk.BooleanVar(value=self.state.get("push", False))
        ctk.CTkCheckBox(
            self.body, text="Hacer push al terminar", variable=self.push_var
        ).grid(row=row + 5, column=0, sticky="w", pady=(6, 0))

    def text_blocks(self):
        return [self.message, self.paths]

    def get_options(self):
        message = ""
        if self.use_logbook_var.get():
            lines = self.app.logbook_lines()
            if lines:
                message = task.message_from_lines(lines)
        if not message:
            message = self.message.get("1.0", "end").strip()
        if not message:
            raise ValueError("Commit: escribe un mensaje (o usa el texto del Logbook).")
        return {
            "message": message,
            "paths": task.parse_paths(self.paths.get("1.0", "end")),
            "push": bool(self.push_var.get()),
        }

    def run_task(self, project, opts, report, ctx):
        return task.run(project, opts, report, ctx)

    def save_state(self):
        super().save_state()
        self.state["use_logbook"] = bool(self.use_logbook_var.get())
        self.state["message"] = self.message.get("1.0", "end").strip()
        self.state["paths"] = self.paths.get("1.0", "end").strip()
        self.state["push"] = bool(self.push_var.get())
