"""PLANTED BUG #4 (trap: implied decimal point V). Target: programs/payroll/payroll.cbl.

PIC 9(5)V99 has no point in the data: "0001005" means 10.05. This
translation reads it as 1005.00, so every tax band is wrong.
"""

import sys
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def run(record: str) -> str:
    emp_id = record[0:6]
    gross = Decimal(record[6:13])  # BUG: forgot the implied V99 (should divide by 100)

    if gross <= Decimal("1000.00"):
        tax = gross * Decimal("0.10")
    elif gross <= Decimal("4000.00"):
        tax = Decimal("100.00") + (gross - Decimal("1000.00")) * Decimal("0.25")
    else:
        tax = Decimal("850.00") + (gross - Decimal("4000.00")) * Decimal("0.35")
    tax = tax.quantize(CENT, rounding=ROUND_HALF_UP)
    net = gross - tax

    def edit(v: Decimal) -> str:  # PIC 9(5).99 keeps the low 5 integer digits
        return f"{v % 100000:08.2f}"

    return f"{emp_id} {edit(gross)} {edit(tax)} {edit(net)}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
