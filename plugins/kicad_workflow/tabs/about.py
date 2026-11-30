import json
import webbrowser
from pathlib import Path
import tkinter as tk
import customtkinter as ctk
from PIL import Image

REPO_URL = "https://github.com/DasReyxr/Xport-n-Push"


def _read_version() -> str:
    """Lee la versión desde metadata.json (PCM) o packages.json (repo local)."""
    here = Path(__file__).resolve().parent
    repo_root = here.parent.parent.parent  # plugins/ o com_github_dasreyxr_kicad-xport-n-push/
    candidates = [
        repo_root / "packages.json",                                              # Local
        repo_root / "metadata.json",                                              # Local
        repo_root.parent.parent / "metadata" / repo_root.name / "metadata.json",  # Instalado vía PCM
    ]
    for path in candidates:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if "packages" in data and data["packages"]:
                    versions = data["packages"][0].get("versions", [])
                else:
                    versions = data.get("versions", [])
                if versions and isinstance(versions, list):
                    return versions[0].get("version", "dev")
            except Exception:
                pass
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
        for name in ("QR.png", "qr.png"):
            for candidate in (
                repo_root / "resources" / name,
                repo_root.parent.parent / "resources" / repo_root.name / name,
            ):
                if candidate.is_file():
                    pil_img = Image.open(candidate)
                    qr_img = ctk.CTkImage(
                        light_image=pil_img,
                        dark_image=pil_img,
                        size=(380, 200),
                    )
                    self.qr_label.configure(image=qr_img, text="")
                    self._qr_ref = qr_img
                    break
            if hasattr(self, "_qr_ref"):
                break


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
