"""PLANTED BUG #2 (trap: ROUNDED means half away from zero).

A plausible "naive AI" translation of payroll.cbl. It looks right, uses
Decimal, and passes most inputs, but it rounds with Python's round(),
which is banker's rounding (half to even). Gross 10.05 -> tax 1.005 -> 1.00,
where COBOL prints 1.01.
"""

import sys
from decimal import Decimal


def run(record: str) -> str:
    emp_id = record[0:6]
    gross = Decimal(record[6:13]) / 100

    if gross <= 1000:
        tax = gross * Decimal("0.10")
    elif gross <= 4000:
        tax = 100 + (gross - 1000) * Decimal("0.25")
    else:
        tax = 850 + (gross - 4000) * Decimal("0.35")
    tax = round(tax, 2)  # BUG: half-to-even
    net = gross - tax

    return f"{emp_id} {gross:08.2f} {tax:08.2f} {net:08.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
