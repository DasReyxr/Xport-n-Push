"""Comportamiento común de los CTkTextbox: Tab, Shift+Tab y Ctrl+A."""
ACCENT = "#883ace"
ACCENT_DARK = "#5b0da1"

    
def inner(textbox):
    """El tk.Text real que vive dentro de un CTkTextbox."""
    return getattr(textbox, "_textbox", textbox)


def bind_textbox(textbox, on_next):
    """Tab -> siguiente bloque (on_next) · Shift+Tab -> tabulador · Ctrl+A -> seleccionar todo."""
    text = inner(textbox)
    text.configure(selectbackground=ACCENT, selectforeground="white",
                   inactiveselectbackground=ACCENT_DARK)


    def next_block(event):
        if event.state & 0x0004:  # Ctrl+Tab -> cambiar pestaña hacia adelante
            app = event.widget.winfo_toplevel()
            return app._step_tab(1) if hasattr(app, "_step_tab") else None
        on_next()
        return "break"  # evita que Tk inserte el tabulador

    def insert_tab(event):
        if event.state & 0x0004:  # Ctrl+Shift+Tab -> cambiar pestaña hacia atrás
            app = event.widget.winfo_toplevel()
            return app._step_tab(-1) if hasattr(app, "_step_tab") else None
        event.widget.insert("insert", "\t")
        return "break"


    def select_all(event):
        w = event.widget
        w.tag_add("sel", "1.0", "end-1c")
        w.mark_set("insert", "end-1c")
        return "break"  # en Tk/X11 Ctrl+A por defecto va al inicio de línea

    text.bind("<Tab>", next_block, add="+")
    text.bind("<Shift-Tab>", insert_tab, add="+")
    text.bind("<ISO_Left_Tab>", insert_tab, add="+")  # así llega Shift+Tab en X11/Linux
    text.bind("<Control-a>", select_all, add="+")
    text.bind("<Control-A>", select_all, add="+")
    # Un Text 'disabled' (el log) no toma foco al hacer clic: se lo damos nosotros
    text.bind("<Button-1>", lambda e: e.widget.focus_set(), add="+")
