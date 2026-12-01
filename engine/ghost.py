"""Ghost runner: compile a COBOL program with GnuCOBOL and run it in a sandbox.

Every run gets:
  * a wall-clock timeout (default 5 s)
  * resource limits on CPU time, memory, output file size and process count
  * a fresh temporary working directory
  * shell=False and a minimal environment

Linux only (the engine runs inside the Docker image). On other platforms the
rlimits are skipped, but the timeout and temp dir still apply.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

try:  # not available on Windows
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]

COBC = os.environ.get("SEANCE_COBC", "cobc")
COBOL_SUFFIXES = (".cbl", ".cob")  # file extensions accepted as COBOL source
CACHE_DIR = Path(os.environ.get("SEANCE_CACHE", Path(tempfile.gettempdir()) / "seance-cache"))

DEFAULT_TIMEOUT_S = 5.0
CPU_LIMIT_S = 5
MEMORY_LIMIT_BYTES = 256 * 1024 * 1024
FILE_SIZE_LIMIT_BYTES = 1 * 1024 * 1024
MAX_PROCESSES = 64

MINIMAL_ENV = {
    "PATH": "/usr/local/bin:/usr/bin:/bin",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
}


class GhostError(Exception):
    """The spirits are silent: compile failure, crash or timeout."""


class GhostTimeout(GhostError):
    """The program ran past its timeout and was killed."""


@dataclass(frozen=True)
class GhostResult:
    stdout: str
    stderr: str
    returncode: int


def _limit_resources() -> None:  # runs in the child, before exec
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_S, CPU_LIMIT_S))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_NPROC, (MAX_PROCESSES, MAX_PROCESSES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setsid()  # own process group, so a timeout kills the whole tree


def compile_cobol(source: str | Path) -> Path:
    """Compile a .cbl or .cob file to a native executable. Cached by source hash."""
    source = Path(source)
    if not source.is_file():
        raise GhostError(f"No COBOL source at {source}")
    if source.suffix.lower() not in COBOL_SUFFIXES:
        raise GhostError(
            f"{source.name} is not a COBOL source: expected one of {', '.join(sorted(COBOL_SUFFIXES))}"
        )
    if shutil.which(COBC) is None:
        raise GhostError("cobc not found: install GnuCOBOL or run inside the Docker image")

    digest = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    binary = CACHE_DIR / f"{source.stem}-{digest}"
    if binary.exists():
        return binary

    proc = subprocess.run(
        [COBC, "-x", "-o", str(binary), str(source)],
        capture_output=True,
        text=True,
        timeout=60,
        shell=False,
    )
    if proc.returncode != 0:
        raise GhostError(f"cobc failed for {source.name}:\n{proc.stderr}")
    return binary


def run_binary(binary: str | Path, stdin: str = "", timeout: float = DEFAULT_TIMEOUT_S) -> GhostResult:
    """Run a compiled COBOL binary with one input record on stdin."""
    if not stdin.endswith("\n"):
        stdin += "\n"
    with tempfile.TemporaryDirectory(prefix="seance-run-") as workdir:
        preexec = _limit_resources if sys.platform.startswith("linux") else None
        try:
            proc = subprocess.run(
                [str(Path(binary).resolve())],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=workdir,
                env=MINIMAL_ENV,
                shell=False,
                preexec_fn=preexec,
            )
        except subprocess.TimeoutExpired as exc:
            raise GhostTimeout(f"{Path(binary).name} ran past {timeout}s and was banished") from exc
    return GhostResult(proc.stdout, proc.stderr, proc.returncode)


def summon(source: str | Path, stdin: str = "", timeout: float = DEFAULT_TIMEOUT_S) -> str:
    """Compile (if needed) and run a COBOL program; return its stdout, trailing newline stripped."""
    result = run_binary(compile_cobol(source), stdin, timeout)
    if result.returncode != 0:
        raise GhostError(f"{Path(source).name} exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout.rstrip("\n")


if __name__ == "__main__":  # python -m engine.ghost programs/payroll/payroll.cbl EMP0010001005
    if len(sys.argv) < 2:
        sys.exit("usage: python -m engine.ghost <program.cbl> [input-record]")
    print(summon(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
