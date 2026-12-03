"""Run an untrusted Python translation in a separate, limited process.

Translations that live in the repo are imported directly by the diff tester.
Translations that arrive over the API or MCP (for example a draft Kiro has not
pushed yet) run here instead: a child Python process started with -I, a temp
working directory, a minimal environment, rlimits on CPU, memory, file size and
process count, and a per-call timeout. The engine container also runs as a
non-root user. This is a guard rail, not a perfect jail, so the API only accepts
uploaded code from callers holding SEANCE_TOKEN.
"""

from __future__ import annotations

import json
import os
import selectors
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]

from engine.ghost import MINIMAL_ENV

WORKER = Path(__file__).with_name("_py_worker.py")

CALL_TIMEOUT_S = 2.0
START_TIMEOUT_S = 10.0
CPU_LIMIT_S = 120  # total for the worker's life (a 1,000-input séance)
MEMORY_LIMIT_BYTES = 512 * 1024 * 1024
FILE_SIZE_LIMIT_BYTES = 1 * 1024 * 1024
MAX_SOURCE_BYTES = 200_000


class SandboxError(Exception):
    """The translation could not be loaded or its worker died."""


class TranslationTimeout(Exception):
    """One call to run(record) took too long."""


def _limit_resources() -> None:  # runs in the child, before exec
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_S, CPU_LIMIT_S))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setsid()


def _raised(name: str, msg: str) -> Exception:
    """An exception whose class name matches the one the translation raised."""
    return type(name, (Exception,), {})(msg)


class PythonSandbox:
    """A callable run(record) -> str backed by a sandboxed worker process.

    Use as a context manager so the worker and its temp dir are cleaned up.
    """

    def __init__(self, source: str, call_timeout: float = CALL_TIMEOUT_S):
        if len(source.encode()) > MAX_SOURCE_BYTES:
            raise SandboxError(f"translation is larger than {MAX_SOURCE_BYTES} bytes")
        self.source = source
        self.call_timeout = call_timeout
        self._dir: tempfile.TemporaryDirectory | None = None
        self._proc: subprocess.Popen | None = None
        self._sel: selectors.BaseSelector | None = None
        self._buf = b""

    # -- lifecycle -------------------------------------------------------
    def __enter__(self) -> "PythonSandbox":
        self._dir = tempfile.TemporaryDirectory(prefix="seance-py-")
        (Path(self._dir.name) / "translation.py").write_text(self.source, encoding="utf-8")
        self._start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop()
        if self._dir is not None:
            self._dir.cleanup()
            self._dir = None

    def _start(self) -> None:
        assert self._dir is not None
        workdir = self._dir.name
        preexec = _limit_resources if sys.platform.startswith("linux") else None
        self._proc = subprocess.Popen(
            [sys.executable, "-I", str(WORKER), str(Path(workdir) / "translation.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=workdir,
            env=MINIMAL_ENV,
            shell=False,
            preexec_fn=preexec,
        )
        self._buf = b""
        self._sel = selectors.DefaultSelector()
        self._sel.register(self._proc.stdout, selectors.EVENT_READ)
        first = self._read_line(START_TIMEOUT_S)
        if first is None:
            self._stop()
            raise SandboxError("translation did not load in time")
        msg = json.loads(first)
        if "fatal" in msg:
            self._stop()
            raise SandboxError(msg["fatal"])

    def _stop(self) -> None:
        if self._sel is not None:
            self._sel.close()
            self._sel = None
        if self._proc is not None:
            if self._proc.poll() is None:
                self._proc.kill()
            self._proc.wait()
            for stream in (self._proc.stdin, self._proc.stdout):
                if stream:
                    stream.close()
            self._proc = None

    # -- I/O -------------------------------------------------------------
    def _read_line(self, timeout: float) -> str | None:
        """Next protocol line, or None on timeout. Raises SandboxError if the worker died."""
        assert self._proc is not None and self._sel is not None
        deadline = time.monotonic() + timeout
        fd = self._proc.stdout.fileno()
        while b"\n" not in self._buf:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            if not self._sel.select(left):
                return None
            chunk = os.read(fd, 65536)
            if not chunk:
                raise SandboxError("translation worker exited (crash, sys.exit or resource limit)")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        return line.decode("utf-8")

    def __call__(self, record: str) -> str:
        if self._proc is None:
            self._start()
        assert self._proc is not None and self._proc.stdin is not None
        try:
            self._proc.stdin.write((json.dumps(record) + "\n").encode())
            self._proc.stdin.flush()
            line = self._read_line(self.call_timeout)
        except (BrokenPipeError, SandboxError):
            self._stop()  # restart on the next call
            raise _raised("WorkerDied", "translation worker exited")
        if line is None:
            self._stop()
            raise TranslationTimeout(f"run(record) took longer than {self.call_timeout}s")
        msg = json.loads(line)
        if "exc" in msg:
            raise _raised(msg["exc"], msg["msg"])
        return msg["out"]
