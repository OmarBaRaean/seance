"""Property-based tests for programs/payroll/payroll.py.

Records come from engine.strategies.record_strategy, built once from the PIC
layout of payroll.cbl, so generated inputs are exactly what the COBOL accepts.
Settings (max_examples) come from the Hypothesis profile in conftest.py.
"""

import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from hypothesis import given

from engine.diff_tester import load_translation
from engine.pic_parser import parse_program
from engine.strategies import decode_record, record_strategy

ROOT = Path(__file__).resolve().parent.parent

FIELDS = parse_program(ROOT / "programs/payroll/payroll.cbl")
RECORDS = record_strategy(FIELDS)
run = load_translation(ROOT / "programs/payroll/payroll.py")


# Feature: payroll-translation, Property 1: EMP_ID passes through unchanged
# Validates: Requirements 2.1
@given(RECORDS)
def test_emp_id_passes_through_unchanged(record):
    assert run(record)[0:6] == record[0:6]


# Feature: payroll-translation, Property 2: Input record round-trip
@given(RECORDS)
def test_input_record_round_trip(record):
    """Validates: Requirements 2.2, 2.5"""
    decoded = decode_record(FIELDS, record)
    emp_id = decoded["IN-EMP-ID"]
    gross = decoded["IN-GROSS"]
    assert emp_id + f"{int(gross * 100):07d}" == record


# Feature: payroll-translation, Property 3: Tax is monotonic in Gross
@given(RECORDS, RECORDS)
def test_tax_is_monotonic_in_gross(record_a, record_b):
    """Validates: Requirements 4.6"""
    gross_a = decode_record(FIELDS, record_a)["IN-GROSS"]
    gross_b = decode_record(FIELDS, record_b)["IN-GROSS"]
    if gross_a > gross_b:
        record_a, record_b = record_b, record_a
        gross_a, gross_b = gross_b, gross_a
    tax_low = Decimal(run(record_a)[16:24])
    tax_high = Decimal(run(record_b)[16:24])
    assert gross_a <= gross_b
    assert tax_low <= tax_high


# Feature: payroll-translation, Property 4: Tax is Raw_Tax rounded half away from zero, once, at the store
@given(RECORDS)
def test_tax_is_raw_tax_rounded_half_away_from_zero_once(record):
    """Validates: Requirements 5.1, 5.5"""
    gross = Decimal(record[6:13]) / Decimal(100)
    if gross <= Decimal("1000.00"):
        raw_tax = gross * Decimal("0.10")
    elif gross <= Decimal("4000.00"):
        raw_tax = Decimal("100.00") + (gross - Decimal("1000.00")) * Decimal("0.25")
    else:
        raw_tax = Decimal("850.00") + (gross - Decimal("4000.00")) * Decimal("0.35")
    tax = Decimal(run(record)[16:24])
    assert tax == raw_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert abs(tax - raw_tax) <= Decimal("0.005")


# Feature: payroll-translation, Property 5: Conservation of Gross across Tax and Net
@given(RECORDS)
def test_conservation_of_gross_across_tax_and_net(record):
    """Validates: Requirements 6.1, 6.2, 6.3"""
    line = run(record)
    gross = Decimal(line[7:15])
    tax = Decimal(line[16:24])
    net = Decimal(line[25:33])
    assert tax + net == gross


# Feature: payroll-translation, Property 6: Output line shape and length
@given(RECORDS)
def test_output_line_shape_and_length(record):
    """Validates: Requirements 1.2, 5.4, 7.1, 7.2"""
    line = run(record)
    assert len(line) == 33
    assert "\n" not in line
    assert line[6] == " "
    assert line[15] == " "
    assert line[24] == " "
    for amount in (line[7:15], line[16:24], line[25:33]):
        assert re.fullmatch(r"[0-9]{5}\.[0-9]{2}", amount)


def _edit_9_5_point_99(amount):
    """Format a Decimal as PIC 9(5).99 using integer and fraction digits only."""
    cents = int(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)
    whole, frac = divmod(cents, 100)
    return str(whole).rjust(5, "0") + "." + str(frac).rjust(2, "0")


# Feature: payroll-translation, Property 7: Output amount round-trip
@given(RECORDS)
def test_output_amount_round_trip(record):
    """Validates: Requirements 7.6"""
    line = run(record)
    amounts = [Decimal(line[a:b]) for a, b in ((7, 15), (16, 24), (25, 33))]
    rebuilt = line[0:6] + " " + " ".join(_edit_9_5_point_99(a) for a in amounts)
    # Layout is EMP_ID, space, gross, space, tax, space, net.
    assert rebuilt == line
