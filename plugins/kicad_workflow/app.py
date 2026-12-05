"""Ventana principal: pestañas, progreso, log y orden de ejecución."""

from functools import partial
from tkinter import messagebox
import tkinter as tk
from pathlib import Path 

import customtkinter as ctk

from .runner import Runner
from .tabs.base import BaseTab
from .tabs.commit import CommitTab
from .tabs.export import ExportTab
from .tabs.logbook import LogbookTab
from .widgets import bind_textbox, inner
from .tabs.about import AboutTab

# Orden de ejecución al correr varias pestañas. El commit SIEMPRE va al final
# para que recoja el README, las capturas y los exports recién generados.
TAB_CLASSES = [LogbookTab, ExportTab, CommitTab, AboutTab]


class App(ctk.CTk):
    def __init__(self, project, config):
        super().__init__()
        self.project = project
        self.config = config
        self.runner = Runner()
        self._indeterminate = False

        self.title(f"Xport n Push - {project.name}")

        base_dir = Path(__file__).resolve().parent
        for candidate in (
            base_dir.parent.parent / "resources" / "icon.png",  # Instalado en PCM (3rdparty/plugins/.../resources/icon.png)
            base_dir.parent / "resources" / "icon.png",         # Si resources está dentro de plugins/
        ):
            if candidate.is_file():
                icon_img = tk.PhotoImage(file=str(candidate))
                self.iconphoto(True, icon_img)
                self._icon_ref = icon_img  # Evita que el garbage collector de Python borre el icono
                break

        self.geometry("740x680")
        self.minsize(620, 560)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self, anchor="w", text=f"{project.name}   ·   {project.root}",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))

        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 8))
        self.tabs = []
        for i, cls in enumerate(TAB_CLASSES, start=1):
            title = f"({i}) {cls.title}"
            frame = self.tabview.add(title)
            self.tabs.append(cls(frame, project, config, self, title))

        self.progress = ctk.CTkProgressBar(self)
        self.progress.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 4))
        self.progress.set(0)
        self.status = ctk.CTkLabel(self, anchor="w", text="Listo")
        self.status.grid(row=3, column=0, sticky="ew", padx=14)

        self.log = ctk.CTkTextbox(self, height=130, state="disabled", wrap="word")
        self.log.grid(row=4, column=0, sticky="ew", padx=12, pady=6)
        self.setup_textbox(self.log)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=5, column=0, sticky="ew", padx=12, pady=(0, 12))
        bar.grid_columnconfigure((0, 1), weight=1)
        self.btn_one = ctk.CTkButton(
            bar, text="Ejecutar esta pestaña  (Ctrl+Enter)", command=self.run_current
        )
        self.btn_one.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.btn_all = ctk.CTkButton(
            bar, text="Ejecutar marcadas  (Ctrl+Shift+Enter)", command=self.run_checked
        )
        self.btn_all.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        for i in range(len(self.tabs)):
            self.bind_all(f"<Control-Key-{i + 1}>", partial(self._goto, i))
        self.bind_all("<Control-Return>", lambda e: self.run_current())
        self.bind_all("<Control-Shift-Return>", lambda e: self.run_checked())
        self.bind("<Control-w>", lambda event: self._on_close())
        self.bind("<Control-W>", lambda event: self._on_close())
        self.bind_all("<Control-Tab>", lambda e: self._step_tab(1))
        self.bind_all("<Control-ISO_Left_Tab>", lambda e: self._step_tab(-1))
        self.bind_all("<Control-Shift-Tab>", lambda e: self._step_tab(-1))
        self.bind_class("Text", "<Control-Tab>", lambda e: self._step_tab(1))
        self.bind_class("Text", "<Control-ISO_Left_Tab>", lambda e: self._step_tab(-1))



        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.tabs[0].focus()

    # ---------- acceso entre pestañas ----------
    def get_tab(self, key):
        return next(t for t in self.tabs if getattr(t, "key", None) == key)

    def logbook_lines(self):
        return self.get_tab("logbook").peek_lines()

    def _step_tab(self, delta: int):
        titles = [t.tab_title for t in self.tabs]
        idx = (titles.index(self.tabview.get()) + delta) % len(titles)
        return self._goto(idx)


    # ---------- bloques de texto ----------
    def setup_textbox(self, textbox):
        """Tab/Shift+Tab/Ctrl+A para un CTkTextbox (lo llaman las pestañas)."""
        bind_textbox(textbox, lambda: self.focus_next_block(textbox))

    def focus_next_block(self, current):
        tab = next((t for t in self.tabs if getattr(t, "tab_title", None) == self.tabview.get()), None)
        blocks = tab.text_blocks() if isinstance(tab, BaseTab) else []
        ring = blocks + [self.log]
        i = ring.index(current) if current in ring else -1
        inner(ring[(i + 1) % len(ring)]).focus_set()

    # ---------- navegación ----------
    def _goto(self, index, _event=None):
        tab = self.tabs[index]
        self.tabview.set(tab.tab_title)
        getattr(tab, "focus", lambda: None)()
        return "break"

    # ---------- ejecución ----------
    def run_current(self):
        current = self.tabview.get()
        tab = next((t for t in self.tabs if getattr(t, "tab_title", None) == current), None)
        if not isinstance(tab, BaseTab):  
            self.set_status("Esta pestaña no ejecuta nada")
            return
        self._execute([tab])


    def run_checked(self):
        self._execute([t for t in self.tabs if isinstance(t, BaseTab) and t.included])
    
    def _execute(self, tabs):
        if self.runner.busy:
            return
        if not tabs:
            self.set_status("No hay pestañas marcadas")
            return

        # Se valida y lee TODO antes de empezar, para no dejar una ejecución a medias
        prepared = []
        for tab in tabs:
            try:
                prepared.append((tab, tab.get_options()))
            except ValueError as e:
                self.tabview.set(tab.tab_title)
                messagebox.showwarning("Falta información", str(e), parent=self)
                return

        self.save_all()
        self._tabs_by_key = {t.key: t for t, _ in prepared}
        ctx = {}  # compartido en esta ejecución (p. ej. render 3D reutilizable)
        # El Runner llama fn(report): run_task(project, opts, report, ctx)
        jobs = [
            (t.key, t.label, partial(t.run_task, self.project, opts, ctx=ctx))
            for t, opts in prepared
        ]

        self._clear_log()
        self._set_busy(True)
        self.runner.start(jobs)
        self.after(100, self._poll)

    def _poll(self):
        finished = False
        for ev in self.runner.drain():
            kind = ev[0]
            if kind == "log":
                self._append_log(ev[1])
            elif kind == "status":
                self.set_status(ev[1])
            elif kind == "progress":
                self._set_progress(ev[1])
            elif kind == "job_start":
                _, _key, label, i, n = ev
                self.set_status(f"({i + 1}/{n}) {label}…")
                self._start_indeterminate()
                self._append_log(f"── {label} ──")
            elif kind == "job_ok":
                self._tabs_by_key[ev[1]].on_success()
                self._append_log(f"✔ {ev[2]} listo")
            elif kind == "job_fail":
                _, _key, label, msg = ev
                self._append_log(f"✘ {label}: {msg}")
                self.set_status(f"Error en {label}")
                messagebox.showerror(f"Error en {label}", msg[-1500:], parent=self)
            elif kind == "finished":
                finished = True
                self._finish(ev[1])
        if not finished:
            self.after(100, self._poll)

    def _finish(self, ok):
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self._indeterminate = False
        self.progress.set(1.0 if ok else 0.0)
        if ok:
            self.set_status("✔ Listo")
        self._set_busy(False)

    # ---------- piezas de UI ----------
    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        self.btn_one.configure(state=state)
        self.btn_all.configure(state=state)

    def set_status(self, text):
        self.status.configure(text=text)

    def _start_indeterminate(self):
        self._indeterminate = True
        self.progress.configure(mode="indeterminate")
        self.progress.start()

    def _set_progress(self, value):
        if self._indeterminate:
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self._indeterminate = False
        self.progress.set(max(0.0, min(1.0, value)))

    def _append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    # ---------- estado / cierre ----------
    def save_all(self):
        for t in self.tabs:
            if isinstance(t, BaseTab):
                t.save_state()

    def _on_close(self):
        if self.runner.busy and not messagebox.askyesno(
            "Xport n Push", "Hay una ejecución en curso. ¿Cerrar de todos modos?", parent=self
        ):
            return
        self.save_all()
        self.destroy()
