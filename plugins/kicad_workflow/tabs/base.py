"""Clase base de las pestañas: casilla 'Incluir', opciones y estado."""

import tkinter as tk

import customtkinter as ctk


class BaseTab:
    key = ""      # clave interna (config, eventos)
    title = ""    # nombre visible, sin numeración
    label = ""    # nombre para mensajes de progreso

    def __init__(self, parent, project, config, app, tab_title):
        self.parent = parent
        self.project = project
        self.config = config
        self.app = app
        self.tab_title = tab_title            # p. ej. "(1) Logbook"
        self.state = config.section(self.key)  # dict persistente

        self.include_var = tk.BooleanVar(value=self.state.get("include", True))
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)
        ctk.CTkCheckBox(
            parent, text="Incluir en «Ejecutar marcadas»", variable=self.include_var
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 6))

        self.body = ctk.CTkFrame(parent, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self.body.grid_columnconfigure(0, weight=1)
        self.build()

    @property
    def included(self):
        return bool(self.include_var.get())

    def build(self):
        raise NotImplementedError

    def get_options(self):
        """Devuelve las opciones para la tarea o lanza ValueError con el motivo."""
        raise NotImplementedError

    def run_task(self, project, opts, report, ctx):
        raise NotImplementedError

    def text_blocks(self):
        """Cuadros de texto de la pestaña, en el orden en que Tab los recorre."""
        return []

    def on_success(self):
        pass

    def focus(self):
        pass

    def save_state(self):
        self.state["include"] = self.included
