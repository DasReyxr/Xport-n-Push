#!/usr/bin/env python3
"""Empaqueta el plugin para el PCM de KiCad y genera packages.json / repository.json.

Local (no toca el repo; escribe en dist/):
    python3 scripts/build_pcm.py
    python3 scripts/build_pcm.py --version 1.0.5
    python3 scripts/build_pcm.py --check-only      # solo valida, sin empaquetar
    python3 scripts/build_pcm.py --next            # solo muestra la versión que se publicará

En GitHub Actions se detecta solo (GITHUB_ACTIONS) y escribe en la raíz del repo.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG_NAME = "kicad_workflow"          # carpeta del paquete dentro de plugins/
# MAJOR.MINOR mínimos. La versión a publicar es la SIGUIENTE a la de packages.json
# (1.1.1 -> 1.1.2). Para saltar a 1.2.0 basta con cambiar esta línea a "1.2".
BASE_VERSION = "1.1"
DEFAULT_REPO = "DasReyxr/Xport-n-Push"
BRANCH = "main"
REQUIRED_META = ("name", "description", "identifier", "type", "author", "license")
REQUIRED_IN_ZIP = (
    "metadata.json",
    "plugins/__init__.py",
    "plugins/kicad_plugin.py",
    f"plugins/{PKG_NAME}/__init__.py",
    f"plugins/{PKG_NAME}/__main__.py",
    f"plugins/{PKG_NAME}/VERSION",
    "resources/icon.png",
)


def fail(msg):
    print(f"✘ {msg}", file=sys.stderr)
    sys.exit(1)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_version(text):
    """'1.1.33' -> (1, 1, 33); '1.1' -> (1, 1, 0)."""
    parts = [int(p) for p in str(text).split(".")]
    return tuple((parts + [0, 0, 0])[:3])


def _entries_in(text):
    """Lista de versiones (dicts) del primer paquete de un packages.json."""
    try:
        versions = json.loads(text)["packages"][0]["versions"]
        return [v for v in versions if isinstance(v, dict) and v.get("version")]
    except (ValueError, KeyError, IndexError, TypeError):
        return []


def load_published(remote=False):
    """Versiones ya publicadas (packages.json, que commitea el workflow).

    Con remote=True consulta también origin/main, para no depender de que tu copia local
    esté al día. Se queda con la lista que tenga la versión más alta.
    """
    texts = []
    if remote:
        try:
            subprocess.run(["git", "-C", str(ROOT), "fetch", "origin", BRANCH, "-q"],
                           capture_output=True, timeout=20)
            r = subprocess.run(["git", "-C", str(ROOT), "show", f"origin/{BRANCH}:packages.json"],
                               capture_output=True, text=True, timeout=20)
            if r.returncode == 0:
                texts.append(r.stdout)
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        texts.append((ROOT / "packages.json").read_text(encoding="utf-8"))
    except OSError:
        pass
    lists = [e for e in (_entries_in(t) for t in texts) if e]
    if not lists:
        return []
    return max(lists, key=lambda lst: max(parse_version(v["version"]) for v in lst))


def published_version(remote=False):
    entries = load_published(remote)
    if not entries:
        return None
    return ".".join(map(str, max(parse_version(v["version"]) for v in entries)))


def history_entries(new_version):
    """Versiones anteriores que se conservan en packages.json (más nueva primero).

    Se descartan las incoherentes (sin hash/URL, o cuya URL no apunta al release de su
    versión, p. ej. una versión editada a mano) y la que se está reconstruyendo.
    """
    keep, dropped = [], []
    for e in load_published(remote=False):
        ver = e["version"]
        ok_fields = e.get("download_url") and e.get("download_sha256")
        if not ok_fields or f"/download/v{ver}/" not in e["download_url"]:
            dropped.append(ver)
        elif parse_version(ver) != parse_version(new_version):
            keep.append(e)
    for ver in dropped:
        print(f"⚠ Se descarta la versión {ver} del historial: su URL/hash no corresponde a su release")
    return sorted(keep, key=lambda e: parse_version(e["version"]), reverse=True)


def default_version(pub):
    """Siguiente a la publicada (1.1.1 -> 1.1.2); si BASE_VERSION es mayor, BASE.0."""
    base = parse_version(BASE_VERSION)
    if pub:
        cur = parse_version(pub)
        if cur[:2] >= base[:2]:
            return f"{cur[0]}.{cur[1]}.{cur[2] + 1}"
    return f"{base[0]}.{base[1]}.0"


def detect_repo(cli_repo):
    if cli_repo:
        return cli_repo
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    try:
        url = subprocess.run(
            ["git", "-C", str(ROOT), "config", "--get", "remote.origin.url"],
            capture_output=True, text=True,
        ).stdout.strip()
        m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?$", url)
        if m:
            return m.group(1)
    except OSError:
        pass
    return DEFAULT_REPO


# ---------------------------------------------------------------- validación
def check_sources():
    """Valida el repo ANTES de empaquetar. Devuelve (metadata, errores, avisos)."""
    errors, warnings = [], []
    meta_path = ROOT / "metadata.json"
    if not meta_path.is_file():
        fail("No existe metadata.json en la raíz del repo")
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except ValueError as e:
        fail(f"metadata.json no es JSON válido: {e}")

    missing = [k for k in REQUIRED_META if not meta.get(k)]
    if missing:
        errors.append("metadata.json: faltan campos: " + ", ".join(missing))
    if meta.get("type") not in (None, "plugin"):
        errors.append(f"metadata.json: type debe ser 'plugin', no '{meta.get('type')}'")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", str(meta.get("identifier", ""))):
        errors.append("metadata.json: identifier con caracteres no válidos")
    if not meta.get("description_full"):
        warnings.append("metadata.json: no tiene description_full")

    plugins = ROOT / "plugins"
    for rel in ("__init__.py", "kicad_plugin.py", f"{PKG_NAME}/__init__.py", f"{PKG_NAME}/__main__.py"):
        if not (plugins / rel).is_file():
            errors.append(f"Falta plugins/{rel}")
    if not (ROOT / "resources" / "icon.png").is_file():
        errors.append("Falta resources/icon.png (lo necesita resources.zip)")
    if not any((ROOT / "resources" / n).is_file() for n in ("QR.png", "qr.png")):
        warnings.append("No hay resources/QR.png: el About mostrará un texto en su lugar")

    # Errores de sintaxis: lo que de otro modo solo descubrirías tras subir
    for f in sorted(plugins.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        try:
            compile(f.read_text(encoding="utf-8"), str(f), "exec")
        except SyntaxError as e:
            errors.append(f"Sintaxis en {f.relative_to(ROOT)}:{e.lineno}: {e.msg}")

    # Archivos que solo difieren en mayúsculas (rompen la extracción en Windows/macOS)
    for base in (plugins, ROOT / "resources"):
        seen = {}
        for f in sorted(base.rglob("*")):
            if "__pycache__" in f.parts:
                continue
            key = f.relative_to(base).as_posix().lower()
            if key in seen:
                errors.append(
                    f"Nombres que solo difieren en mayúsculas: "
                    f"{seen[key].relative_to(ROOT)} y {f.relative_to(ROOT)}"
                )
            seen[key] = f
    return meta, errors, warnings


# ------------------------------------------------------------------ empaquetado
def build(meta, version, kicad_version, repo, out):
    identifier = meta["identifier"]
    repo_owner, repo_name = repo.split("/", 1)
    tag = f"v{version}"
    out.mkdir(parents=True, exist_ok=True)

    build_dir = Path(tempfile.mkdtemp(prefix="build_pcm_"))
    try:
        pkg_meta = dict(meta)
        pkg_meta["versions"] = [{"version": version, "status": "stable",
                                 "kicad_version": kicad_version}]
        (build_dir / "metadata.json").write_text(json.dumps(pkg_meta, indent=2), encoding="utf-8")

        shutil.copytree(ROOT / "plugins", build_dir / "plugins",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # VERSION va DESPUÉS del copytree y solo en la copia: el repo no se modifica
        pkg_dir = build_dir / "plugins" / PKG_NAME
        pkg_dir.mkdir(parents=True, exist_ok=True)
        (pkg_dir / "VERSION").write_text(version, encoding="utf-8")

        if (ROOT / "resources").is_dir():
            shutil.copytree(ROOT / "resources", build_dir / "resources")

        install_size = sum(f.stat().st_size for f in build_dir.rglob("*") if f.is_file())

        zip_name = f"{identifier}-{version}.zip"
        zip_path = out / zip_name
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(build_dir.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(build_dir).as_posix())
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)

    download_url = f"https://github.com/{repo}/releases/download/{tag}/{zip_name}"
    pkg_entry = dict(meta)
    previous = history_entries(version)
    pkg_entry["versions"] = [{
        "version": version, "status": "stable", "kicad_version": kicad_version,
        "download_url": download_url,
        "download_sha256": sha256(zip_path.read_bytes()),
        "download_size": zip_path.stat().st_size,
        "install_size": install_size,
    }] + previous
    print("✔ Historial en packages.json: " + ", ".join(
        [f"{version} (nueva)"] + [e["version"] for e in previous]))
    packages_bytes = json.dumps(
        {"name": f"Repositorio de {repo_name}", "packages": [pkg_entry]}, indent=2
    ).encode("utf-8")
    (out / "packages.json").write_bytes(packages_bytes)

    icon = ROOT / "resources" / "icon.png"
    resources_zip = out / "resources.zip"
    with zipfile.ZipFile(resources_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(icon, f"{identifier}/icon.png")

    now_ts = int(time.time())
    now_utc = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now_ts))
    raw = f"https://raw.githubusercontent.com/{repo}/{BRANCH}"
    repo_data = {
        "$schema": "https://go.kicad.org/pcm/schemas/v1#/definitions/Repository",
        "name": f"Repositorio de {repo_name}",
        "maintainer": {"name": repo_owner,
                       "contact": {"github": f"https://github.com/{repo_owner}"}},
        "packages": {"url": f"{raw}/packages.json", "sha256": sha256(packages_bytes),
                     "update_time_utc": now_utc, "update_timestamp": now_ts},
        "resources": {"url": f"{raw}/resources.zip",
                      "sha256": sha256(resources_zip.read_bytes()),
                      "update_time_utc": now_utc, "update_timestamp": now_ts},
    }
    (out / "repository.json").write_text(json.dumps(repo_data, indent=2), encoding="utf-8")
    return zip_path, tag


def verify_zip(zip_path):
    """Abre el zip recién creado y comprueba que trae lo imprescindible."""
    with zipfile.ZipFile(zip_path) as zf:
        if zf.testzip() is not None:
            fail(f"Zip dañado: {zip_path}")
        names = set(zf.namelist())
    missing = [n for n in REQUIRED_IN_ZIP if n not in names]
    if missing:
        fail("Al zip le faltan: " + ", ".join(missing))
    return sorted(names)


def main():
    in_ci = bool(os.environ.get("GITHUB_ACTIONS"))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", help="p. ej. 1.1.5 (por defecto: la siguiente a la publicada)")
    ap.add_argument("--repo", help="usuario/repo (por defecto se detecta)")
    ap.add_argument("--kicad-version", default="10.0", help="versión mínima de KiCad (por defecto 10.0)")
    ap.add_argument("--out", help="carpeta de salida (CI: raíz del repo; local: dist/)")
    ap.add_argument("--check-only", action="store_true", help="solo validar, sin empaquetar")
    ap.add_argument("--next", action="store_true", help="solo mostrar la versión que se publicaría")
    args = ap.parse_args()

    pub = published_version(remote=not in_ci)
    version = args.version or default_version(pub)
    print(f"Versión publicada: {pub or '(ninguna)'}  →  se publicará: {version}")
    if args.next:
        return

    meta, errors, warnings = check_sources()
    for w in warnings:
        print(f"⚠ {w}")
    if errors:
        for e in errors:
            print(f"✘ {e}", file=sys.stderr)
        fail(f"{len(errors)} error(es): corrígelos antes de subir")
    print("✔ Validación del repo correcta")
    if args.check_only:
        return

    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){0,2}", version):
        fail(f"Versión no válida para el PCM: '{version}' (usa x.y.z numérico)")
    if pub and parse_version(version) <= parse_version(pub):
        msg = (f"La versión {version} no es mayor que la ya publicada ({pub}): "
               "el PCM no la ofrecería como actualización")
        if in_ci:
            fail(msg)  # en CI: no se publica una versión que retrocede
        print(f"⚠ {msg}")
    out = Path(args.out).resolve() if args.out else (ROOT if in_ci else ROOT / "dist")
    repo = detect_repo(args.repo)

    zip_path, tag = build(meta, version, args.kicad_version, repo, out)
    names = verify_zip(zip_path)

    print(f"✔ {zip_path.name}  ({zip_path.stat().st_size / 1024:.1f} KB, {len(names)} archivos)")
    for n in names:
        print(f"    {n}")
    print(f"✔ packages.json, repository.json y resources.zip en {out}")

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"zip_name={zip_path.name}\ntag={tag}\n")
    if not in_ci:
        print("\nPara probarlo en KiCad sin subir nada: Plugin and Content Manager → "
              f"«Install from File…» → {zip_path}")


if __name__ == "__main__":
    main()