import json
import sys
import webbrowser
from pathlib import Path

import customtkinter as ctk

try:
    from PIL import Image
except ImportError:  # sin Pillow se muestra un texto en lugar del QR
    Image = None

REPO_URL = "https://github.com/DasReyxr/Xport-n-Push"
HERE = Path(__file__).resolve()


def _find_resource(name):
    """Busca resources/<name> en el repo local y en la instalación del PCM
    (<3rdparty>/resources/<id_del_plugin>/)."""
    parents = list(HERE.parents)[:6]
    for i, base in enumerate(parents):
        yield base / "resources" / name
        for sub in parents[:i]:
            yield base / "resources" / sub.name / name


def _first_existing(names):
    for name in names:
        for cand in _find_resource(name):
            if cand.is_file():
                return cand
    return None


def _read_version() -> str:
    """VERSION (lo escribe el workflow al empaquetar) o, en desarrollo, los JSON del repo."""
    try:
        v = (HERE.parents[1] / "VERSION").read_text(encoding="utf-8").strip()
        if v:
            return v
    except OSError:
        pass
    root = HERE.parents[3]  # raíz del repo en desarrollo local
    for path in (root / "packages.json", root / "metadata.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            versions = (data["packages"][0] if data.get("packages") else data).get("versions", [])
            if versions:
                return versions[0].get("version", "dev")
        except (OSError, ValueError, KeyError, IndexError, AttributeError):
            continue
    return "dev"

class AboutTab:
    title = "About"

    def __init__(self, frame, project, config, app, tab_title):
        self.frame = frame
        self.project = project
        self.config = config
        self.app = app
        self.tab_title = tab_title

        container = ctk.CTkFrame(frame)
        container.pack(expand=True, fill="both", padx=16, pady=16)

        ctk.CTkLabel(
            container,
            text="Xport-n-Push",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(pady=(14, 2))

        version = _read_version()
        ctk.CTkLabel(
            container,
            text=f"Versión: v{version}",
            font=ctk.CTkFont(size=13),
            text_color="gray70",
        ).pack(pady=(0, 10))

        # Contenedor del QR
        self.qr_frame = ctk.CTkFrame(
            container,
            width=380,
            height=200,
            corner_radius=12,
            border_width=2,
            border_color="gray40",
        )
        self.qr_frame.pack(pady=8)
        self.qr_frame.pack_propagate(False)

        self.qr_label = ctk.CTkLabel(
            self.qr_frame,
            text="[ QR GitHub ]",
            font=ctk.CTkFont(size=12),
            text_color="gray60",
        )
        self.qr_label.pack(expand=True)

        # Carga resources/QR.png (o qr.png) usando CTkImage nativo
        here = Path(__file__).resolve().parent
        repo_root = here.parent.parent.parent
        qr_path = _first_existing(("QR.png", "qr.png"))
        if qr_path and Image is not None:
            try:
                pil_img = Image.open(qr_path)
                self._qr_ref = ctk.CTkImage(
                    light_image=pil_img, dark_image=pil_img, size=(380, 200)
                )
                self.qr_label.configure(image=self._qr_ref, text="")
            except Exception as e:  # decorativo: queda el texto «[ QR GitHub ]»
                print(f"[about] no se pudo cargar el QR: {e}", file=sys.stderr)


        # Link clicable al repositorio
        ctk.CTkButton(
            container,
            text="Visitar repositorio en GitHub",
            fg_color="transparent",
            hover_color=("gray85", "gray25"),
            text_color=("#1f6aa5", "#4ea8de"),
            font=ctk.CTkFont(size=13, underline=True),
            cursor="hand2",
            command=lambda: webbrowser.open(REPO_URL),
        ).pack(pady=(10, 0))

    def is_checked(self) -> bool:
        return False

    def save_state(self):
        pass

    def focus(self):
        pass
