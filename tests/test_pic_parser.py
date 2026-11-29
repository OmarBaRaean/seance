from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from engine.pic_parser import Pic, UnsupportedPic, parse_pic, parse_program, parse_record
from engine.strategies import decimal_values, decode_record, field_text, record_strategy


@pytest.mark.parametrize(
    "text, expected",
    [
        ("9(5)", Pic("numeric", False, 5, 0)),
        ("999", Pic("numeric", False, 3, 0)),
        ("S9(3)", Pic("numeric", True, 3, 0)),
        ("9(5)V99", Pic("numeric", False, 5, 2)),
        ("9(3)V9(4)", Pic("numeric", False, 3, 4)),
        ("S9(7)V9(2).", Pic("numeric", True, 7, 2)),
        ("V99", Pic("numeric", False, 0, 2)),
        ("X(10)", Pic("alnum", length=10)),
        ("XXX", Pic("alnum", length=3)),
        ("x(4)", Pic("alnum", length=4)),
    ],
)
def test_supported_shapes(text, expected):
    assert parse_pic(text) == expected


@pytest.mark.parametrize("text", ["Z(5)9", "9(5).99", "A(3)", "S9V9V9", "9S9", "X9", "", "9(19)", "-9(4)"])
def test_unsupported_shapes_speak_clearly(text):
    with pytest.raises(UnsupportedPic, match="spirits are silent"):
        parse_pic(text)


def test_payroll_input_record(root):
    fields = parse_program(root / "programs/payroll/payroll.cbl")
    assert [(f.name, f.offset, f.width) for f in fields] == [("IN-EMP-ID", 0, 6), ("IN-GROSS", 6, 7)]
    assert fields[1].pic == Pic("numeric", False, 5, 2)


def test_signed_input_needs_separate_sign():
    src = """
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  IN-REC.
           05  IN-AMT  PIC S9(5)V99.
       PROCEDURE DIVISION.
           ACCEPT IN-REC.
    """
    with pytest.raises(UnsupportedPic, match="SIGN IS LEADING SEPARATE"):
        parse_record(src)
    ok = src.replace("S9(5)V99.", "S9(5)V99 SIGN IS LEADING SEPARATE.")
    assert parse_record(ok)[0].width == 8


def test_redefines_is_out_of_scope():
    src = """
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  IN-REC.
           05  A  PIC 9(4).
           05  B  REDEFINES A PIC X(4).
       PROCEDURE DIVISION.
           ACCEPT IN-REC.
    """
    with pytest.raises(UnsupportedPic, match="REDEFINES"):
        parse_record(src)


# --- property tests: generated values always fit their PIC -----------------

numeric_pics = st.builds(
    lambda s, i, d: Pic("numeric", s, i, d),
    st.booleans(),
    st.integers(0, 9),
    st.integers(0, 6),
).filter(lambda p: p.digits > 0)


@given(numeric_pics.flatmap(lambda p: st.tuples(st.just(p), decimal_values(p))))
def test_generated_decimals_fit_their_pic(pic_and_value):
    pic, value = pic_and_value
    assert value.as_tuple().exponent >= -pic.dec_digits
    assert abs(value) < Decimal(10) ** pic.int_digits
    if not pic.signed:
        assert value >= 0


def _payroll_fields():
    from pathlib import Path

    return parse_program(Path(__file__).resolve().parent.parent / "programs/payroll/payroll.cbl")


@given(record_strategy(_payroll_fields()))
def test_generated_records_have_exact_width(record):
    fields = _payroll_fields()
    assert len(record) == sum(f.width for f in fields)
    values = decode_record(fields, record)
    assert 0 <= values["IN-GROSS"] <= Decimal("99999.99")


@given(st.data())
def test_alnum_fields_are_space_padded(data):
    from engine.pic_parser import Field

    n = data.draw(st.integers(1, 20))
    text = data.draw(field_text(Field("F", Pic("alnum", length=n))))
    assert len(text) == n and "\n" not in text
