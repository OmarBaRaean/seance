"""Reference translation of programs/invoice_totals/invoice_totals.cbl (engine tests only).

Hand-written to check the ghost on invoice_totals; the demo translation comes from Kiro.
Traps: silent high-order overflow (5), unsigned drops the sign (6), ON SIZE ERROR,
implied decimal V (4), fixed-width output (7).
"""

import sys
from decimal import Decimal


def run(record: str) -> str:
    inv_id = record[0:6].ljust(6)                       # IN-INV-ID   PIC X(6)
    qty = Decimal(int(record[6:10]))                    # IN-QTY      PIC 9(4)
    price = Decimal(int(record[10:17])).scaleb(-2)      # IN-PRICE    PIC 9(5)V99
    discount = Decimal(int(record[17:24])).scaleb(-2)   # IN-DISCOUNT PIC 9(5)V99

    subtotal = (qty * price) % Decimal(10**7)           # WS-SUBTOTAL PIC 9(7)V99, no SIZE ERROR
    total = subtotal - discount
    if abs(total) >= Decimal(10**6):                    # WS-TOTAL PIC 9(6)V99 ON SIZE ERROR
        return f"{inv_id} OVERFLOW"
    total = abs(total)                                  # unsigned field drops the sign
    return f"{inv_id} {subtotal:010.2f} {total:09.2f}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
