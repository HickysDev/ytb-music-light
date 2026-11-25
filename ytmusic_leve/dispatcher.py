"""Roda funções bloqueantes fora da thread da UI e entrega o resultado nela.

- Pool próprio (nunca destruído; a saída usa os._exit), para não travar o "Sair".
- `guard`: callable avaliado na thread da UI antes de entregar; se False, o resultado é
  descartado (resposta atrasada de uma página/faixa que não é mais a atual).
"""
from __future__ import annotations

import logging
import traceback

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

log = logging.getLogger(__name__)


class _Dispatcher(QObject):
    done = Signal(object)  # job

    def __init__(self):
        super().__init__()
        self.done.connect(self._deliver)
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(4)
        self.sync = False  # testes: executa na hora, na mesma thread

        self.live: set = set()
        self.on_session_expired = None  # callable(erro), definido pela janela principal

    @Slot(object)
    def _deliver(self, job):
        self.live.discard(job)
        try:
            if job.guard is not None and not job.guard():
                # resposta descartada, mas sessão expirada precisa chegar a alguém
                if job.error is not None and type(job.error).__name__ == "SessionExpired" and self.on_session_expired:
                    self.on_session_expired(job.error)
                return
            if job.error is not None:
                if job.on_err:
                    job.on_err(job.error)
                else:
                    log.warning("tarefa sem tratador de erro falhou: %s", job.error)
            elif job.on_ok:
                job.on_ok(job.result)
        except RuntimeError as e:  # widget já destruído
            if "already deleted" not in str(e) and "Internal C++ object" not in str(e):
                log.exception("erro ao entregar resultado")
        except Exception:  # noqa: BLE001
            log.exception("erro ao entregar resultado")


class _Job(QRunnable):
    def __init__(self, fn, args, on_ok, on_err, guard):
        super().__init__()
        self.setAutoDelete(False)  # o objeto Python segura a referência até a entrega
        self.fn, self.args, self.on_ok, self.on_err, self.guard = fn, args, on_ok, on_err, guard
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.fn(*self.args)
        except Exception as e:  # noqa: BLE001
            self.error = e
            log.debug("tarefa falhou: %s", traceback.format_exc())
        DISPATCHER.done.emit(self)


DISPATCHER: _Dispatcher | None = None


def init():
    global DISPATCHER
    if DISPATCHER is None:
        DISPATCHER = _Dispatcher()
    return DISPATCHER


def run_async(fn, *args, on_ok=None, on_err=None, guard=None):
    d = init()
    job = _Job(fn, args, on_ok, on_err, guard)
    d.live.add(job)
    if d.sync:
        job.run()
        return job
    d.pool.start(job)
    return job
