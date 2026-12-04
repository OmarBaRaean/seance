"""Python resurrection of programs/payroll/payroll.cbl.

Source of truth: programs/payroll/payroll.cbl (the COBOL program is always right).

COBOL traps handled here (see .kiro/steering/cobol-semantics.md):
  1. No floats: every number is a decimal.Decimal built from str or int.
  2. ROUNDED rounds half AWAY from zero (ROUND_HALF_UP), not banker's rounding.
  3. Without ROUNDED, COBOL truncates toward zero (ROUND_DOWN).
  4. Implied decimal point V: "0001005" means 10.05.
  5. Silent high-order overflow: only the 5 low-order integer digits are kept.
  6. Unsigned fields (no S) drop the sign: the absolute value is stored.
  7. Fixed-width records: PIC X(n) padded/truncated, PIC 9(5).99 prints a
     zero-padded literal-point amount such as 00010.05.
"""

import sys
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

# --- Business rules (IF IN-GROSS <= 1000.00 / <= 4000.00 cascade) ---------
CENT = Decimal("0.01")  # quantum for a 2-decimal store

BAND_1_LIMIT = Decimal("1000.00")  # first band upper bound
BAND_2_LIMIT = Decimal("4000.00")  # second band upper bound

RATE_1 = Decimal("0.10")  # first 1,000.00
RATE_2 = Decimal("0.25")  # 1,000.01 - 4,000.00
RATE_3 = Decimal("0.35")  # above 4,000.00

BAND_2_BASE = Decimal("100.00")  # tax carried into band 2
BAND_3_BASE = Decimal("850.00")  # tax carried into band 3

# --- Field layout ----------------------------------------------------------
EMP_ID_WIDTH = 6  # IN-EMP-ID PIC X(6)
GROSS_DIGITS = 7  # IN-GROSS PIC 9(5)V99
GROSS_SCALE = 2  # IN-GROSS PIC 9(5)V99 (V99: two implied decimals)
FIELD_INT_DIGITS = 5  # WS-TAX / WS-NET PIC 9(5)V99


def _store_unsigned(value, rounding):
    """Store into a PIC 9(5)V99 target (traps 5 and 6).

    Quantize to CENT with the given rounding mode, drop the sign, and keep
    the integer part modulo 10**5 (high-order truncation).
    """
    quantized = abs(value.quantize(CENT, rounding=rounding))
    int_part = int(quantized)
    frac_part = quantized - int_part
    return Decimal(int_part % 10**FIELD_INT_DIGITS) + frac_part


def _edit(value):
    """Format a stored 9(5)V99 value as PIC 9(5).99, e.g. 00010.05 (trap 7)."""
    cents = int(value * 100)
    return f"{cents // 100:0{FIELD_INT_DIGITS}d}.{cents % 100:02d}"


def _tax_bands(gross):
    """Exact Raw_Tax from the IF/ELSE band cascade (no intermediate rounding)."""
    if gross <= BAND_1_LIMIT:
        return gross * RATE_1
    if gross <= BAND_2_LIMIT:
        return BAND_2_BASE + (gross - BAND_1_LIMIT) * RATE_2
    return BAND_3_BASE + (gross - BAND_2_LIMIT) * RATE_3


def run(record):
    """Translate one 13-char input record into the 33-char output line."""
    emp_id = record[0:EMP_ID_WIDTH].ljust(EMP_ID_WIDTH)  # IN-EMP-ID PIC X(6)
    # IN-GROSS PIC 9(5)V99: implied decimal point
    gross = Decimal(int(record[EMP_ID_WIDTH:EMP_ID_WIDTH + GROSS_DIGITS])) / 100

    raw_tax = _tax_bands(gross)
    tax = _store_unsigned(raw_tax, ROUND_HALF_UP)  # COMPUTE WS-TAX ROUNDED
    net = _store_unsigned(gross - tax, ROUND_DOWN)  # COMPUTE WS-NET (truncates)

    return f"{emp_id} {_edit(gross)} {_edit(tax)} {_edit(net)}"


if __name__ == "__main__":
    print(run(sys.stdin.readline().rstrip("\n")))
