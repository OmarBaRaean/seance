"""Engine operations shared by the HTTP API (engine/api.py) and the MCP server.

Programs and translations can be named (files in the repo) or supplied as
source text. Named files are restricted to the programs/ folder. Every Python
translation, named or supplied, runs in engine.py_sandbox.
"""

from __future__ import annotations

import os
import re
import tempfile
import threading
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from engine.diff_tester import PROGRAMS, ROOT, ProgressFn, find_cobol_source, interrogate
from engine.ghost import COBOL_SUFFIXES, GhostError, GhostTimeout, compile_cobol, run_binary
from engine.pic_parser import UnsupportedPic, parse_pic, parse_program
from engine.py_sandbox import PythonSandbox, SandboxError

NAME = re.compile(r"^[a-z0-9_]{1,40}$")
MAX_COBOL_BYTES = 100_000
MAX_PYTHON_BYTES = 100_000
MAX_RECORD_CHARS = 4_000
MAX_EXAMPLES = 1_000

# Hypothesis is not built for many concurrent searches, and the free hosting
# tier has a fraction of a CPU, so séances (API and MCP) queue behind this.
diff_slots = threading.BoundedSemaphore(int(os.environ.get("SEANCE_MAX_DIFFS", "1")))


class BadRequest(ValueError):
    """The caller asked for something invalid; the message is safe to show."""


# -- locating sources ------------------------------------------------------

def program_names() -> list[str]:
    return sorted(
        d.name
        for d in PROGRAMS.iterdir()
        if d.is_dir() and NAME.match(d.name) and find_cobol_source(d.name).is_file()
    )


def cobol_path(program: str) -> Path:
    if not NAME.match(program or ""):
        raise BadRequest("program must be a folder name under programs/ (lowercase letters, digits, _)")
    path = find_cobol_source(program)
    if not path.is_file():
        raise BadRequest(f"no COBOL program named {program!r}")
    return path


def translation_path(rel: str) -> Path:
    """A .py file inside programs/, given relative to the repo root (e.g. programs/planted/p2_bankers.py)."""
    path = (ROOT / rel).resolve()
    if path.suffix != ".py" or PROGRAMS.resolve() not in path.parents or not path.is_file():
        raise BadRequest(f"no translation at {rel!r} (must be a .py file under programs/)")
    return path


_TRAP = re.compile(r"PLANTED BUG #(\d+) \(trap: ([^)]*)\)")


def translations_for(program: str) -> list[dict]:
    """The program's own translation plus any planted bug whose docstring names its .cbl.

    Each entry: {"path": repo path, "kind": "translation" | "planted", "label": short text}.
    """
    cbl = cobol_path(program)
    found = []
    own = cbl.with_suffix(".py")
    if own.is_file():
        found.append({"path": own.relative_to(ROOT).as_posix(), "kind": "translation",
                      "label": f"{own.name}, the translation"})
    for planted in sorted((PROGRAMS / "planted").glob("*.py")):
        head = planted.read_text(encoding="utf-8", errors="replace")[:2000]
        if f"{program}.cbl" not in head:
            continue
        m = _TRAP.search(head)
        label = f"Planted bug {m.group(1)}: {m.group(2)}" if m else f"Planted bug: {planted.stem}"
        found.append({"path": planted.relative_to(ROOT).as_posix(), "kind": "planted", "label": label})
    return found


class CobolSource:
    """A COBOL file on disk: a repo program, or uploaded text written to a temp dir."""

    def __init__(self, program: str | None = None, cobol: str | None = None):
        if bool(program) == bool(cobol):
            raise BadRequest("give exactly one of program (a name) or cobol (source text)")
        self._tmp: tempfile.TemporaryDirectory | None = None
        if program:
            self.path = cobol_path(program)
            self.label = self.path.relative_to(ROOT).as_posix()
        else:
            if len(cobol.encode()) > MAX_COBOL_BYTES:
                raise BadRequest(f"COBOL source is larger than {MAX_COBOL_BYTES} bytes")
            self._tmp = tempfile.TemporaryDirectory(prefix="seance-cbl-")
            self.path = Path(self._tmp.name) / f"uploaded{COBOL_SUFFIXES[0]}"
            self.path.write_text(cobol, encoding="utf-8")
            self.label = "<uploaded COBOL>"

    def __enter__(self) -> "CobolSource":
        return self

    def __exit__(self, *exc) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()


def python_source(translation: str | None, python: str | None) -> tuple[str, str]:
    """(source text, label) for a named translation or uploaded source."""
    if bool(translation) == bool(python):
        raise BadRequest("give exactly one of translation (a repo path) or python (source text)")
    if translation:
        path = translation_path(translation)
        return path.read_text(encoding="utf-8"), path.relative_to(ROOT).as_posix()
    if len(python.encode()) > MAX_PYTHON_BYTES:
        raise BadRequest(f"Python source is larger than {MAX_PYTHON_BYTES} bytes")
    return python, "<uploaded Python>"


def _check_record(record: str) -> None:
    if len(record) > MAX_RECORD_CHARS or "\n" in record.rstrip("\n"):
        raise BadRequest(f"record must be one line of at most {MAX_RECORD_CHARS} characters")


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


# -- operations --------------------------------------------------------------

def describe_pic(pic: str) -> dict:
    try:
        p = parse_pic(pic)
    except UnsupportedPic as exc:
        raise BadRequest(str(exc)) from exc
    width = p.length if p.kind == "alnum" else p.digits
    return {
        "pic": pic,
        "kind": p.kind,
        "signed": p.signed,
        "int_digits": p.int_digits,
        "dec_digits": p.dec_digits,
        "length": p.length,
        "width": width,
        "max_value": None if p.kind == "alnum" else str(Decimal(p.max_unscaled).scaleb(-p.dec_digits)),
    }


def describe_record(program: str | None = None, cobol: str | None = None) -> dict:
    with CobolSource(program, cobol) as src:
        try:
            fields = parse_program(src.path)
        except UnsupportedPic as exc:
            raise BadRequest(str(exc)) from exc
        return {
            "cobol_file": src.label,
            "record_width": sum(f.width for f in fields),
            "fields": [
                {
                    "name": f.name,
                    "pic": describe_pic_text(f),
                    "kind": f.pic.kind,
                    "signed": f.pic.signed,
                    "sign_separate": f.sign_separate,
                    "offset": f.offset,
                    "width": f.width,
                    "dec_digits": f.pic.dec_digits,
                }
                for f in fields
            ],
        }


def describe_pic_text(f) -> str:
    p = f.pic
    if p.kind == "alnum":
        return f"X({p.length})"
    text = ("S" if p.signed else "") + f"9({p.int_digits})"
    if p.dec_digits:
        text += f"V9({p.dec_digits})"
    return text


def list_programs() -> list[dict]:
    out = []
    for name in program_names():
        entry = {"name": name, "cobol_file": cobol_path(name).relative_to(ROOT).as_posix()}
        entry["translations"] = translations_for(name)
        try:
            entry["record"] = describe_record(program=name)
        except BadRequest as exc:
            entry["record"] = {"error": str(exc)}
        out.append(entry)
    return out


def run_cobol(record: str, program: str | None = None, cobol: str | None = None) -> dict:
    _check_record(record)
    with CobolSource(program, cobol) as src:
        try:
            binary = compile_cobol(src.path)
            result = run_binary(binary, record)
        except GhostTimeout as exc:
            return {"cobol_file": src.label, "output": None, "error": str(exc)}
        except GhostError as exc:
            raise BadRequest(str(exc)) from exc
        return {
            "cobol_file": src.label,
            "output": result.stdout.rstrip("\n"),
            "returncode": result.returncode,
            "stderr": result.stderr.strip()[:2000],
        }


def run_python(record: str, translation: str | None = None, python: str | None = None) -> dict:
    _check_record(record)
    source, label = python_source(translation, python)
    try:
        with PythonSandbox(source) as run:
            try:
                return {"python_file": label, "output": run(record).rstrip("\n"), "error": None}
            except Exception as exc:
                return {"python_file": label, "output": None, "error": f"{type(exc).__name__}: {exc}"}
    except SandboxError as exc:
        raise BadRequest(str(exc)) from exc


def run_diff(
    program: str | None = None,
    cobol: str | None = None,
    translation: str | None = None,
    python: str | None = None,
    examples: int = 200,
    seed: int | None = None,
    on_progress: ProgressFn | None = None,
) -> dict:
    if not 1 <= examples <= MAX_EXAMPLES:
        raise BadRequest(f"examples must be between 1 and {MAX_EXAMPLES}")
    if program and not translation and not python:
        own = cobol_path(program).with_suffix(".py")
        if not own.is_file():
            raise BadRequest(f"{program} has no translation yet; pass translation or python")
        translation = own.relative_to(ROOT).as_posix()
    source, py_label = python_source(translation, python)
    with CobolSource(program, cobol) as src:
        try:
            with PythonSandbox(source) as run:
                verdict = interrogate(
                    src.path, py_label, examples, on_progress=on_progress, seed=seed, translation=run
                )
        except SandboxError as exc:
            raise BadRequest(str(exc)) from exc
        data = asdict(verdict)
        data["cobol_file"] = src.label
        data["python_file"] = py_label
        if program:
            data["program"] = program
        data["summary"] = verdict.summary()
        return _jsonable(data)
