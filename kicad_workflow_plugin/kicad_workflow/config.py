"""Estado de las casillas y opciones, guardado por proyecto."""

import json
import os
from pathlib import Path


def default_path():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "kicad_workflow" / "config.json"


class Config:
    def __init__(self, project_root, path=None):
        self.path = Path(path) if path else default_path()
        self.key = str(project_root)
        self.data = self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        if not isinstance(data.get("projects"), dict):
            data["projects"] = {}
        return data

    def section(self, name):
        proj = self.data["projects"].setdefault(self.key, {})
        return proj.setdefault(name, {})

    def save(self):
        # Se vuelve a leer para no pisar lo que otro proyecto abierto haya guardado
        current = self._load()
        current["projects"][self.key] = self.data["projects"].get(self.key, {})
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass
