"""Turn COBOL PIC fields into Hypothesis strategies.

Every generated record is exactly the bytes the COBOL program expects to ACCEPT:
numbers zero-padded on the left (with a leading '+'/'-' for SIGN LEADING
SEPARATE fields), text padded with spaces on the right.

Values are biased toward the places COBOL bites: zero, the field maximum,
and amounts ending in 5 (half-cent cases that expose rounding bugs).
"""

from __future__ import annotations

from decimal import Decimal

from hypothesis import strategies as st

from engine.pic_parser import Field, Pic

# Printable characters that are safe in a one-line ACCEPT.
ALNUM_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 -.,/&"


def unscaled_values(pic: Pic) -> st.SearchStrategy[int]:
    """Integers for a numeric PIC, ignoring the implied decimal point."""
    top = pic.max_unscaled
    low = -top if pic.signed else 0
    edges = sorted({0, 1, 5, top, top - 5 if top >= 5 else 0, low})
    halves = st.integers(0, max(0, top // 10)).map(lambda n: n * 10 + 5).filter(lambda n: n <= top)
    any_value = st.integers(low, top)
    picks = [any_value, st.sampled_from(edges), halves]
    if pic.signed:
        picks.append(halves.map(lambda n: -n))
    return st.one_of(*picks)


def decimal_values(pic: Pic) -> st.SearchStrategy[Decimal]:
    """Decimal values a numeric PIC can hold (with the implied point applied)."""
    return unscaled_values(pic).map(lambda n: Decimal(n).scaleb(-pic.dec_digits))


def encode_numeric(field: Field, unscaled: int) -> str:
    digits = str(abs(unscaled)).rjust(field.pic.digits, "0")
    if len(digits) > field.pic.digits:
        raise ValueError(f"{unscaled} does not fit {field.name}")
    if field.sign_separate:
        return ("-" if unscaled < 0 else "+") + digits
    return digits


def field_text(field: Field) -> st.SearchStrategy[str]:
    """The exact characters of one field inside a record."""
    if field.pic.kind == "alnum":
        n = field.pic.length
        return st.text(ALNUM_ALPHABET, min_size=0, max_size=n).map(lambda s: s.ljust(n))
    return unscaled_values(field.pic).map(lambda v: encode_numeric(field, v))


def record_strategy(fields: list[Field]) -> st.SearchStrategy[str]:
    """Whole input records: the concatenation of every field, in order."""
    return st.tuples(*(field_text(f) for f in fields)).map("".join)


def decode_record(fields: list[Field], record: str) -> dict[str, str | Decimal]:
    """Split a record back into named values (handy for showing counterexamples)."""
    out: dict[str, str | Decimal] = {}
    for f in fields:
        chunk = record[f.offset : f.offset + f.width]
        if f.pic.kind == "alnum":
            out[f.name] = chunk
        else:
            out[f.name] = Decimal(int(chunk)).scaleb(-f.pic.dec_digits)
    return out
