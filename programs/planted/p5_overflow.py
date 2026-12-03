"""PLANTED BUG #5 (trap: silent high-order overflow). Target: programs/invoice_totals/invoice_totals.cbl.

WS-SUBTOTAL is PIC 9(7)V99. When quantity x price needs more than 7
integer digits, COBOL silently drops the leftmost ones (no ON SIZE ERROR on
that COMPUTE). This translation keeps every digit, so big invoices print a
too-wide subtotal or wrongly report OVERFLOW.
"""

import sys
from decimal import Decimal


def run(record: str) -> str:
    inv_id = record[0:6]
    qty = Decimal(record[6:10])
    price = Decimal(record[10:17]).scaleb(-2)
    discount = Decimal(record[17:24]).scaleb(-2)

    subtotal = qty * price  # BUG: should keep only the low 7 integer digits
    total = subtotal - discount
    if abs(total) >= 1000000:
        return f"{inv_id} OVERFLOW"
    return f"{inv_id} {subtotal:010.2f} {abs(total):09.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
