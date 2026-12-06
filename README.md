# Xport-n-Push


<table>
  <tr>
    <th align="center">LogBook (1)</th>
    <th align="center">Xport (2)</th>
    <th align="center">Commit (3)</th>
  </tr>
  <tr>
    <td align="center">
      <img src="src/README/image-2.png" width="280" alt="LogBook">
    </td>
    <td align="center">
      <img src="src/README/image-1.png" width="280" alt="Xport">
    </td>
    <td align="center">
      <img src="src/README/image-3.png" width="280" alt="Commit">
    </td>
  </tr>
</table>
Plugin para KiCad que automatiza la generación de vistas 2D/3D, esquemáticos y entradas de logbook.
Un botón en el editor de PCB abre una ventana con tres pestañas independientes:

1. **Logbook**: captura 3D con timestamp + entrada al inicio del `README.md`.
2. **Exportar**: archivos finales con nombre fijo en `exports/` (se sobrescriben).
3. **Commit**: `git add` + commit (+ push opcional). En «Ejecutar marcadas» siempre va al final.

Atajos: `Ctrl+1/2/3` cambian de pestaña, `Ctrl+Enter` ejecuta la pestaña actual,
`Ctrl+Shift+Enter` ejecuta las marcadas.

## Instalación (Linux)

```bash
sudo apt install python3-tk python3-venv
python3 -m venv ~/.venvs/kicad-workflow
~/.venvs/kicad-workflow/bin/pip install customtkinter
```

Copia esta carpeta a `~/.local/share/kicad/10.0/scripting/plugins/` y reinicia KiCad.
Si tenías el plugin anterior (carpeta `Xport`), bórralo para no tener botones duplicados.
Otro intérprete: define `KICAD_WORKFLOW_PYTHON`. Errores de arranque: `~/.cache/kicad_workflow.log`.

## Requisitos
`kicad-cli`, `inkscape` (PNG del esquemático) y `git`. Guarda el PCB (Ctrl+S) antes de ejecutar:
`kicad-cli` lee los archivos desde disco.

## Estructura
- `kicad_plugin.py`: botón de KiCad, lanza la app con `Popen` (KiCad no se congela).
- `kicad_workflow/app.py`, `tabs/`: interfaz (customtkinter).
- `kicad_workflow/tasks/`: lógica sin interfaz (`logbook`, `export`, `commit`, `common`).
- `kicad_workflow/runner.py`: hilo de ejecución y cola de eventos hacia la UI.
- `kicad_workflow/config.py`: estado de las casillas, por proyecto, en `~/.config/kicad_workflow/`.
- `kicad_workflow/utils.py`: funciones auxiliares.

# Debugging
Probar desde terminal con un proyecto de prueba:
```bash
PYTHONPATH=plugins ~/.venvs/kicad-workflow/bin/python -m kicad_workflow CAD_Test
```

venv
```
~/.venvs/kicad-workflow/bin/pip 
```

## PCM Scripts
Only Validates
```bash
python3 scripts/build_pcm.py --check-only
```
Check Next Version
```bash
python3 scripts/build_pcm.py --next
```