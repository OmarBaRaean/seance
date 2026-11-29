---
inclusion: fileMatch
fileMatchPattern: "programs/**/*.py"
---

# Translation style for resurrected programs

Each `programs/<name>/<name>.py` must:

1. Expose `def run(record: str) -> str`: takes the exact input line the COBOL
   program reads (no trailing newline) and returns the exact line it displays.
   The diff tester calls this function.
2. Also work as a script: read one line from stdin and print `run(line)`.
3. Mirror the COBOL structure: one Python constant or helper per COBOL field,
   with the original COBOL name in a comment, e.g.
   `GROSS_SCALE = 2  # IN-GROSS PIC 9(5)V99`.
4. Use only the standard library (`decimal`, `dataclasses`). No numpy, no float.
5. Put a docstring at the top naming the source `.cbl` file and listing which
   traps from `cobol-semantics.md` apply to this program.
6. Keep business rules (tax bands, rates, limits) as named `Decimal` constants
   at the top of the file.

Template:
```python
"""Resurrected from programs/payroll/payroll.cbl.
Traps: ROUNDED (2), implied decimal V (4), fixed-width output (7).
"""
from decimal import Decimal, ROUND_HALF_UP
import sys

CENT = Decimal("0.01")


def run(record: str) -> str:
    ...


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
```
