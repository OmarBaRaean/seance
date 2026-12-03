"""PLANTED BUG #1 (trap: no floats, ever). Target: programs/payroll/payroll.cbl.

Looks careful: it even rounds half up with Decimal. But it does the tax
arithmetic in float first, so a half-cent case like 0.035 is really
0.034999999... by the time it reaches Decimal, and rounds down.
"""

import sys
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def run(record: str) -> str:
    emp_id = record[0:6]
    gross = int(record[6:13]) / 100  # BUG: float money

    if gross <= 1000:
        tax = gross * 0.10
    elif gross <= 4000:
        tax = 100 + (gross - 1000) * 0.25
    else:
        tax = 850 + (gross - 4000) * 0.35
    tax = Decimal(tax).quantize(CENT, rounding=ROUND_HALF_UP)
    gross_d = Decimal(record[6:13]).scaleb(-2)
    net = gross_d - tax

    return f"{emp_id} {gross_d:08.2f} {tax:08.2f} {net:08.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
