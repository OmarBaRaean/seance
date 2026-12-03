"""PLANTED BUG #3 (trap: without ROUNDED, COBOL truncates). Target: programs/loan_interest/loan_interest.cbl.

The COMPUTE has no ROUNDED, so COBOL drops the extra decimals. This
translation rounds half up out of habit, so any interest ending in
half a cent or more comes out one cent too high.
"""

import sys
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def run(record: str) -> str:
    loan_id = record[0:6]
    principal = Decimal(record[6:15]).scaleb(-2)
    rate = Decimal(record[15:21]).scaleb(-4)
    interest = (principal * rate / 1200).quantize(CENT, rounding=ROUND_HALF_UP)  # BUG: should truncate
    return f"{loan_id} {principal:010.2f} {interest:010.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
