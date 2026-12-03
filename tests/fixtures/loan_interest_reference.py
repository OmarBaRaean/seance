"""Reference translation of programs/loan_interest/loan_interest.cbl (engine tests only).

Hand-written to check the ghost on loan_interest; the demo translation comes from Kiro.
Traps: no ROUNDED so truncate (3), implied decimal V (4), fixed-width output (7).
"""

import sys
from decimal import ROUND_DOWN, Decimal

CENT = Decimal("0.01")


def run(record: str) -> str:
    loan_id = record[0:6].ljust(6)                      # IN-LOAN-ID   PIC X(6)
    principal = Decimal(int(record[6:15])).scaleb(-2)   # IN-PRINCIPAL PIC 9(7)V99
    rate = Decimal(int(record[15:21])).scaleb(-4)       # IN-RATE      PIC 9(2)V9(4)
    interest = (principal * rate / Decimal(1200)).quantize(CENT, rounding=ROUND_DOWN)
    interest = interest % Decimal(10**7)                # WS-INTEREST  PIC 9(7)V99
    return f"{loan_id} {principal:010.2f} {interest:010.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
