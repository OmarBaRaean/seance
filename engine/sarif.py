"""Write ghost verdicts as SARIF 2.1.0, so mismatches show up as PR annotations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from engine.diff_tester import Verdict

RULES = {
    "ghost-mismatch": "The Python translation disagrees with the original COBOL program.",
    "ghost-silent": "The séance could not be held (unsupported PIC, compile error or import error).",
}


def _relative(path: str, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def to_sarif(verdicts: list["Verdict"], root: Path) -> dict:
    results = []
    for v in verdicts:
        if v.resurrected:
            continue
        if v.error:
            rule, text = "ghost-silent", f"{v.program}: {v.error}"
        else:
            rule = "ghost-mismatch"
            text = (
                f"The ghost of {v.program}.cbl rejects this translation. "
                f"Input {v.counterexample!r} ({v.counterexample_fields}): "
                f"COBOL printed {v.cobol_output!r}, Python printed {v.python_output!r}."
            )
        results.append(
            {
                "ruleId": rule,
                "level": "error",
                "message": {"text": text},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": _relative(v.python_file, root)},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Seance ghost",
                        "informationUri": "https://github.com/",
                        "rules": [
                            {"id": rid, "shortDescription": {"text": desc}} for rid, desc in RULES.items()
                        ],
                    }
                },
                "results": results,
            }
        ],
    }


def write_sarif(verdicts: list["Verdict"], path: str | Path, root: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_sarif(verdicts, root), indent=2), encoding="utf-8")
