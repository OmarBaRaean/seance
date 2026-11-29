"""Reference translation of programs/payroll/payroll.cbl, used ONLY to test the engine.

This is not the demo translation: programs/payroll/payroll.py is written by
Kiro's "The Medium" agent. This file exists so the engine's own tests have a
known-good translation to accept.
Traps: ROUNDED (2), implied decimal V (4), fixed-width output (7).
"""

import sys
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
BAND_1_LIMIT = Decimal("1000.00")
BAND_2_LIMIT = Decimal("4000.00")
RATE_1, RATE_2, RATE_3 = Decimal("0.10"), Decimal("0.25"), Decimal("0.35")
BAND_2_BASE = Decimal("100.00")
BAND_3_BASE = Decimal("850.00")


def _edit(value: Decimal) -> str:  # PIC 9(5).99
    return f"{value:08.2f}"


def run(record: str) -> str:
    emp_id = record[0:6].ljust(6)  # IN-EMP-ID PIC X(6)
    gross = Decimal(int(record[6:13])) / 100  # IN-GROSS PIC 9(5)V99

    if gross <= BAND_1_LIMIT:
        tax = gross * RATE_1
    elif gross <= BAND_2_LIMIT:
        tax = BAND_2_BASE + (gross - BAND_1_LIMIT) * RATE_2
    else:
        tax = BAND_3_BASE + (gross - BAND_2_LIMIT) * RATE_3
    tax = tax.quantize(CENT, rounding=ROUND_HALF_UP)  # COMPUTE WS-TAX ROUNDED
    net = gross - tax  # COMPUTE WS-NET (exact, no rounding needed)

    return f"{emp_id} {_edit(gross)} {_edit(tax)} {_edit(net)}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
