"""Ejecuta tareas en un hilo y manda los eventos a la UI por una cola."""

import queue
import threading
import traceback

from .tasks.common import TaskError


class Report:
    """Lo que ven las tareas para informar su avance (seguro entre hilos)."""

    def __init__(self, q):
        self._q = q

    def log(self, msg):
        self._q.put(("log", str(msg)))

    def status(self, msg):
        self._q.put(("status", str(msg)))

    def progress(self, fraction):
        self._q.put(("progress", float(fraction)))


class Runner:
    def __init__(self):
        self.events = queue.Queue()
        self._thread = None

    @property
    def busy(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, jobs):
        """jobs: lista de (clave, etiqueta, fn(report)), se ejecutan en orden."""
        self._thread = threading.Thread(target=self._work, args=(jobs,), daemon=True)
        self._thread.start()

    def _work(self, jobs):
        ok = True
        try:
            for i, (key, label, fn) in enumerate(jobs):
                self.events.put(("job_start", key, label, i, len(jobs)))
                try:
                    fn(Report(self.events))
                except TaskError as e:
                    self.events.put(("job_fail", key, label, str(e)))
                    ok = False
                    break
                except Exception:
                    self.events.put(("job_fail", key, label, traceback.format_exc()))
                    ok = False
                    break
                self.events.put(("job_ok", key, label))
        finally:
            self.events.put(("finished", ok))

    def drain(self):
        out = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                return out
