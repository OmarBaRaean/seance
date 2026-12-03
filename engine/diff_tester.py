"""Diff tester: the ghost judges a Python translation.

For each program, generate input records from the COBOL PIC declarations, run
every record through the original COBOL (the ghost) and the Python translation,
and compare outputs byte for byte. On a mismatch, Hypothesis shrinks the record
to the simplest one that still disagrees.

    python -m engine.diff_tester --all --examples 1000
    python -m engine.diff_tester --program payroll --examples 10000
    python -m engine.diff_tester --cobol programs/payroll/payroll.cbl --python programs/planted/p2_bankers.py
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from hypothesis import HealthCheck, Phase, find, settings
from hypothesis.errors import NoSuchExample

from engine.ghost import COBOL_SUFFIXES, GhostError, GhostTimeout, compile_cobol, run_binary
from engine.pic_parser import UnsupportedPic, parse_program
from engine.strategies import decode_record, record_strategy

ROOT = Path(__file__).resolve().parent.parent
PROGRAMS = ROOT / "programs"

ProgressFn = Callable[[int, int], None]  # (inputs_tried, inputs_planned)


@dataclass
class Verdict:
    program: str
    cobol_file: str
    python_file: str
    resurrected: bool
    inputs_tried: int
    inputs_planned: int
    duration_s: float
    counterexample: str | None = None
    counterexample_fields: dict[str, str] = field(default_factory=dict)
    cobol_output: str | None = None
    python_output: str | None = None
    error: str | None = None

    def summary(self) -> str:
        if self.error:
            return f"💀 {self.program}: {self.error}"
        if self.resurrected:
            return f"✨ {self.program}: RESURRECTED — {self.inputs_tried:,} inputs agree ({self.duration_s:.1f}s)"
        return (
            f"👻 {self.program}: REJECTED after {self.inputs_tried:,} inputs ({self.duration_s:.1f}s)\n"
            f"   input  : {self.counterexample!r}\n"
            f"   fields : {self.counterexample_fields}\n"
            f"   COBOL  : {self.cobol_output!r}\n"
            f"   Python : {self.python_output!r}"
        )


def load_translation(path: str | Path) -> Callable[[str], str]:
    """Import a translation file and return its run(record) -> str function."""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"seance_translation_{abs(hash(path))}", path)
    if spec is None or spec.loader is None:
        raise GhostError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    run = getattr(module, "run", None)
    if not callable(run):
        raise GhostError(f"{path.name} has no run(record) function")
    return run


def _python_output(run: Callable[[str], str], record: str) -> str:
    try:
        return str(run(record)).rstrip("\n")
    except Exception as exc:  # a crash is a mismatch, not a tester failure
        return f"<python crashed: {type(exc).__name__}: {exc}>"


def _cobol_output(binary: Path, record: str) -> str:
    try:
        result = run_binary(binary, record)
    except GhostTimeout:
        return "<cobol timed out>"
    if result.returncode != 0:
        return f"<cobol exited {result.returncode}: {result.stderr.strip()[:200]}>"
    return result.stdout.rstrip("\n")


def interrogate(
    cobol_file: str | Path,
    python_file: str | Path,
    examples: int = 1000,
    on_progress: ProgressFn | None = None,
    seed: int | None = None,
    translation: Callable[[str], str] | None = None,
) -> Verdict:
    """Hold one séance: does the Python agree with the COBOL on `examples` inputs?

    `translation` lets a caller pass a ready-made run(record) callable (for
    example a sandboxed upload); otherwise `python_file` is imported.
    """
    cobol_file, python_file = Path(cobol_file), Path(python_file)
    name = cobol_file.stem
    start = time.monotonic()

    def verdict(**kw) -> Verdict:
        return Verdict(
            program=name,
            cobol_file=str(cobol_file),
            python_file=str(python_file),
            inputs_planned=examples,
            duration_s=time.monotonic() - start,
            **kw,
        )

    try:
        fields = parse_program(cobol_file)
        binary = compile_cobol(cobol_file)
        run = translation if translation is not None else load_translation(python_file)
    except (UnsupportedPic, GhostError, OSError, SyntaxError) as exc:
        return verdict(resurrected=False, inputs_tried=0, error=str(exc))

    tried = 0
    first_failure_at: int | None = None

    def disagrees(record: str) -> bool:
        nonlocal tried, first_failure_at
        if first_failure_at is None:
            tried += 1
            if on_progress and (tried % 25 == 0 or tried == examples):
                on_progress(tried, examples)
        bad = _cobol_output(binary, record) != _python_output(run, record)
        if bad and first_failure_at is None:
            first_failure_at = tried
        return bad

    config = settings(
        max_examples=examples,
        database=None,
        deadline=None,
        derandomize=seed is not None,
        suppress_health_check=list(HealthCheck),
        phases=[Phase.generate, Phase.shrink],
    )
    strategy = record_strategy(fields)

    try:
        record = find(strategy, disagrees, settings=config)
    except NoSuchExample:
        if on_progress:
            on_progress(tried, examples)
        return verdict(resurrected=True, inputs_tried=tried)

    decoded = {k: str(v) for k, v in decode_record(fields, record).items()}
    return verdict(
        resurrected=False,
        inputs_tried=first_failure_at or tried,
        counterexample=record,
        counterexample_fields=decoded,
        cobol_output=_cobol_output(binary, record),
        python_output=_python_output(run, record),
    )


def discover() -> list[tuple[Path, Path]]:
    """(cobol, python) pairs for every programs/<name>/<name>.cbl or .cob that has a .py next to it."""
    sources = (p for p in PROGRAMS.glob("*/*") if p.is_file() and p.suffix.lower() in COBOL_SUFFIXES)
    pairs = []
    for cbl in sorted(sources):
        py = cbl.with_suffix(".py")
        if py.exists():
            pairs.append((cbl, py))
    return pairs


def find_cobol_source(program: str) -> Path:
    """programs/<program>/<program>.cbl or .cob, whichever exists (.cbl preferred)."""
    folder = PROGRAMS / program
    for suffix in COBOL_SUFFIXES:
        candidate = folder / f"{program}{suffix}"
        if candidate.is_file():
            return candidate
    return folder / f"{program}{COBOL_SUFFIXES[0]}"  # missing; compile_cobol reports it


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Let the old code judge the new code.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--all", action="store_true", help="every programs/<name>/ with a .cbl/.cob and a .py")
    target.add_argument("--program", help="name of a folder under programs/")
    target.add_argument("--cobol", help="path to a .cbl or .cob file (use with --python)")
    parser.add_argument("--python", help="path to the Python translation (with --cobol)")
    parser.add_argument("--examples", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=None, help="any value makes the run reproducible (derandomized)")
    parser.add_argument("--sarif", help="write mismatches as SARIF to this path")
    parser.add_argument("--json", action="store_true", help="print verdicts as JSON")
    args = parser.parse_args(argv)

    if args.all:
        pairs = discover()
        if not pairs:
            print("No programs with both a .cbl/.cob and a .py yet — nothing to judge.")
    elif args.program:
        cbl = find_cobol_source(args.program)
        pairs = [(cbl, Path(args.python) if args.python else cbl.with_suffix(".py"))]
    else:
        if not args.python:
            parser.error("--cobol needs --python")
        pairs = [(Path(args.cobol), Path(args.python))]

    verdicts = [interrogate(c, p, args.examples, seed=args.seed) for c, p in pairs]

    if args.json:
        import json

        print(json.dumps([asdict(v) for v in verdicts], indent=2))
    else:
        for v in verdicts:
            print(v.summary())

    if args.sarif:
        from engine.sarif import write_sarif

        write_sarif(verdicts, args.sarif, ROOT)

    return 0 if all(v.resurrected for v in verdicts) else 1


if __name__ == "__main__":
    sys.exit(main())
