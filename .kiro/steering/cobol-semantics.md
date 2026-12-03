---
inclusion: manual
---

# COBOL semantics: the traps

Naive translations break on these. Every translation must handle all of them.
Each trap has a planted bug in `programs/planted/` that the ghost must catch.

## 1. No floats, ever
COBOL numbers are fixed-point decimals. Use `decimal.Decimal` for every numeric
field and every intermediate value. Build Decimals from strings or ints, never
from float literals: `Decimal("0.10")`, not `Decimal(0.10)`.

## 2. `ROUNDED` means half AWAY from zero
`COMPUTE X ROUNDED = ...` rounds half away from zero. Python's `round()` and the
default `Decimal` context use banker's rounding (half to even). They differ:

| Exact result | COBOL `ROUNDED` | Python `round(x, 2)` |
|---|---|---|
| 1.005 | 1.01 | 1.00 |
| 475.005 | 475.01 | 475.00 |
| -2.345 | -2.35 | -2.34 |

Correct:
```python
from decimal import Decimal, ROUND_HALF_UP
tax = (gross * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```
`ROUND_HALF_UP` in Python's `decimal` rounds half away from zero for negatives
too, which matches COBOL.

## 3. Without `ROUNDED`, COBOL truncates
`COMPUTE X = ...` (no `ROUNDED`) drops extra decimal digits toward zero.
Use `quantize(..., rounding=ROUND_DOWN)`. Never `int()` on a float.

## 4. Implied decimal point `V`
`PIC 9(5)V99` holds 7 digits with an implied point: the input text `0001005`
means `10.05`. Parse as `Decimal(text) / 100` (or scale by `10 ** m` for `V9(m)`).
The point is not in the data.

## 5. Silent overflow (high-order truncation)
If a result has more integer digits than the field allows, COBOL drops the
leftmost digits: 123456 stored in `PIC 9(5)` becomes 23456. No error is raised
unless the statement has `ON SIZE ERROR`, in which case the target field is left
unchanged and the `ON SIZE ERROR` branch runs.
Emulate with `value % (10 ** n)` on the integer part (keeping the sign rules below).

## 6. Unsigned fields drop the sign
A field without `S` (e.g. `PIC 9(5)V99`) stores the absolute value. Moving -12.50
into it stores 12.50. Only `S9...` fields keep negative values.

## 7. Fixed-width records
- `PIC X(n)` is padded with spaces on the right to exactly n characters, and
  truncated on the right if longer.
- Numeric display fields are zero-padded on the left.
- Edited pictures like `PIC 9(5).99` print a literal point: `00010.05`.
- Output must match the COBOL output byte for byte (except the trailing newline).

## Order of evaluation
Follow the exact order of COBOL statements. Apply rounding or truncation only
where COBOL stores into a field, not to intermediate parts of one `COMPUTE`.
