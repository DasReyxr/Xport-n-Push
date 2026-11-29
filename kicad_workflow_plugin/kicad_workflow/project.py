"""Rutas del proyecto KiCad y detección de git."""

import subprocess
from dataclasses import dataclass
from pathlib import Path


class ProjectError(Exception):
    pass


@dataclass
class Project:
    root: Path
    name: str
    sch: Path
    pcb: Path
    readme: Path
    exports: Path
    logdir: Path

    @classmethod
    def load(cls, path):
        root = Path(path).expanduser().resolve()
        if not root.is_dir():
            raise ProjectError(f"No existe la carpeta del proyecto:\n{root}")

        pcb = root / f"{root.name}.kicad_pcb"
        if not pcb.is_file():
            found = sorted(root.glob("*.kicad_pcb"))
            if len(found) != 1:
                raise ProjectError(f"No encontré un único .kicad_pcb en:\n{root}")
            pcb = found[0]

        return cls(
            root=root,
            name=root.name,
            sch=pcb.with_suffix(".kicad_sch"),
            pcb=pcb,
            readme=root / "README.md",
            exports=root / "exports",
            logdir=root / "design" / "logfile",
        )

    def in_git_repo(self):
        try:
            r = subprocess.run(
                ["git", "-C", str(self.root), "rev-parse", "--is-inside-work-tree"],
                capture_output=True, text=True,
            )
        except OSError:
            return False
        return r.returncode == 0
