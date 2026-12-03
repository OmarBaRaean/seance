"""PLANTED BUG #7 (trap: fixed-width records). Target: programs/payroll/payroll.cbl.

All the arithmetic is right, but the output is not fixed width: amounts are
printed without zero padding (10.05 instead of 00010.05) and the employee ID
is stripped of trailing spaces. Downstream programs that read by column break.
"""

import sys
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def run(record: str) -> str:
    emp_id = record[0:6].strip()  # BUG: X(6) must stay 6 characters
    gross = Decimal(record[6:13]).scaleb(-2)

    if gross <= Decimal("1000.00"):
        tax = gross * Decimal("0.10")
    elif gross <= Decimal("4000.00"):
        tax = Decimal("100.00") + (gross - Decimal("1000.00")) * Decimal("0.25")
    else:
        tax = Decimal("850.00") + (gross - Decimal("4000.00")) * Decimal("0.35")
    tax = tax.quantize(CENT, rounding=ROUND_HALF_UP)
    net = gross - tax

    return f"{emp_id} {gross:.2f} {tax:.2f} {net:.2f}"  # BUG: PIC 9(5).99 is zero-padded


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
