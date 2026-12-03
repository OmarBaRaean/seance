"""PLANTED BUG #6 (trap: unsigned fields drop the sign). Target: programs/invoice_totals/invoice_totals.cbl.

WS-TOTAL is PIC 9(6)V99, with no S, so a discount bigger than the subtotal
stores the absolute value. This translation keeps the minus sign.
"""

import sys
from decimal import Decimal


def run(record: str) -> str:
    inv_id = record[0:6]
    qty = Decimal(record[6:10])
    price = Decimal(record[10:17]).scaleb(-2)
    discount = Decimal(record[17:24]).scaleb(-2)

    subtotal = (qty * price) % 10000000
    total = subtotal - discount  # BUG: PIC 9 (unsigned) should drop the sign
    if abs(total) >= 1000000:
        return f"{inv_id} OVERFLOW"
    return f"{inv_id} {subtotal:010.2f} {total:09.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
