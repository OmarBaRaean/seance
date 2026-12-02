# Requirements Document

## Introduction

This spec covers the Python translation of the COBOL payroll program `programs/payroll/payroll.cbl` into `programs/payroll/payroll.py`. The program reads one fixed-width employee record, computes banded income tax and net pay, and displays one fixed-width output line.

The COBOL program is the source of truth. `payroll.cbl` is never edited. When the Translation and the Ghost disagree, the Translation is wrong. Correctness is proven by the Diff_Tester (`engine/diff_tester.py`), which feeds Hypothesis-generated records derived from the PIC clauses to both programs and compares outputs byte for byte. Tests run only in the GitHub Actions CI workflow (`.github/workflows/ci.yml`), inside the engine Docker image.

Traps from `.kiro/steering/cobol-semantics.md` that apply: no floats (1), `ROUNDED` half away from zero (2), truncation without `ROUNDED` (3), implied decimal `V` (4), silent high-order overflow (5), unsigned fields drop the sign (6), fixed-width records (7). For every record the Diff_Tester generates, traps 5 and 6 cannot fire (maximum tax is 34450.00 and net pay is never negative), but the Translation still applies the store rules so that it mirrors the COBOL.

**Input domain.** The Translation is specified for Valid_Records, the records the Diff_Tester's `record_strategy` produces: 6 characters of EMP-ID followed by exactly 7 ASCII digits. Records whose columns 7-13 are not all digits (including records shorter than 13 characters) are outside this spec; see Open Questions.

## Glossary

- **Translation**: The Python module `programs/payroll/payroll.py`, the resurrected version of `payroll.cbl`.
- **Run_Function**: The function `run(record: str) -> str` exposed by the Translation.
- **Ghost**: The original `programs/payroll/payroll.cbl`, compiled with GnuCOBOL and executed by the sandboxed ghost runner (`engine/ghost.py`).
- **Diff_Tester**: The differential tester `engine/diff_tester.py` (`interrogate`), which compares the Translation's output with the Ghost's output for generated records.
- **Record**: One input line as read by the COBOL `ACCEPT IN-REC`, without the trailing newline.
- **Valid_Record**: A Record of exactly 13 characters whose columns 1-6 are any characters from the Diff_Tester alphabet (`engine/strategies.py` `ALNUM_ALPHABET`, including spaces) and whose columns 7-13 are 7 ASCII digits.
- **EMP_ID**: Field `IN-EMP-ID PIC X(6)`, columns 1-6 of the Record.
- **Gross**: Field `IN-GROSS PIC 9(5)V99`, columns 7-13 of the Record, an unsigned value with 5 integer digits and 2 implied decimal digits.
- **Raw_Tax**: The exact, unrounded result of the tax band expression for a Gross.
- **Tax**: Field `WS-TAX PIC 9(5)V99`, the value of Raw_Tax after the `COMPUTE WS-TAX ROUNDED` store.
- **Net**: Field `WS-NET PIC 9(5)V99`, the value of `IN-GROSS - WS-TAX` after the `COMPUTE WS-NET` store (no `ROUNDED`).
- **Unsigned_Store**: The COBOL store rule for a `PIC 9(5)V99` target: drop the sign, keep 2 decimal digits, and keep only the 5 low-order integer digits (integer part modulo 10^5).
- **Half_Away_Rounding**: Rounding to 2 decimal places where an exact half is rounded away from zero (`decimal.ROUND_HALF_UP`), as COBOL `ROUNDED` requires.
- **Truncation**: Dropping decimal digits beyond the second toward zero (`decimal.ROUND_DOWN`), as COBOL does without `ROUNDED`.
- **Edited_Amount**: The 8-character text of a `PIC 9(5).99` field: 5 zero-padded integer digits, a literal `.`, and 2 decimal digits (e.g. `00010.05`).
- **Output_Line**: The 33-character line displayed by `DISPLAY OUT-REC`: EMP_ID, a space, the Edited_Amount of Gross, a space, the Edited_Amount of Tax, a space, and the Edited_Amount of Net.
- **Planted_Bankers_Bug**: The deliberately broken translation `programs/planted/p2_bankers.py`, which rounds Tax with Python `round()` (half to even).

## Requirements

### Requirement 1: Module interface

**User Story:** As a Séance maintainer, I want the Translation to expose the standard interface, so that the Diff_Tester and command-line users can run it like any other resurrected program.

#### Acceptance Criteria

1. THE Translation SHALL expose a Run_Function named `run` that accepts one Record as a `str` and returns one Output_Line as a `str`.
2. THE Run_Function SHALL return the Output_Line without a trailing newline.
3. WHEN the Translation is executed as a script, THE Translation SHALL read one line from standard input, remove the trailing newline, and print the Run_Function result for that line.
4. THE Translation SHALL import only modules from the Python standard library.
5. THE Translation SHALL start with a module docstring that names `programs/payroll/payroll.cbl` as the source and lists the applicable traps 1 to 7 from `cobol-semantics.md`.
6. THE Translation SHALL define the tax business rules (band limits 1000.00 and 4000.00, rates 0.10, 0.25 and 0.35, band bases 100.00 and 850.00) as named module-level `Decimal` constants.
7. THE Translation SHALL define one named constant or helper per COBOL field it uses, with the original COBOL field name and PIC clause in a comment.

### Requirement 2: Input record layout

**User Story:** As a payroll operator, I want the Translation to read the same fixed-width record as the COBOL program, so that existing input files work unchanged.

#### Acceptance Criteria

1. WHEN the Run_Function receives a Valid_Record, THE Run_Function SHALL take EMP_ID as columns 1-6 of the Record, preserving every character including leading, embedded and trailing spaces.
2. WHEN the Run_Function receives a Valid_Record, THE Run_Function SHALL take Gross as the integer value of columns 7-13 divided by 100, so that the Record `EMP0010001005` yields EMP_ID `EMP001` and Gross `10.05`.
3. WHEN the Run_Function receives a Record shorter than 6 characters, THE Run_Function SHALL pad EMP_ID with spaces on the right to 6 characters.
4. WHEN the Run_Function receives a Record longer than 13 characters, THE Run_Function SHALL use only the first 13 characters of the Record.
5. FOR ALL Valid_Records, encoding the decoded EMP_ID and Gross back into a 13-character Record (EMP_ID unchanged, Gross multiplied by 100 and zero-padded to 7 digits) SHALL reproduce the original Record (round-trip property).

### Requirement 3: Decimal arithmetic

**User Story:** As a payroll auditor, I want every amount computed in exact decimal arithmetic, so that no cent is lost to binary floating point.

#### Acceptance Criteria

1. THE Translation SHALL represent Gross, Raw_Tax, Tax, Net and every intermediate numeric value as `decimal.Decimal`.
2. THE Translation SHALL construct every `Decimal` constant and value from a `str` or an `int`.
3. THE Translation SHALL compute Raw_Tax exactly, with no rounding or truncation applied to any intermediate term of the band expression.

### Requirement 4: Tax bands

**User Story:** As a payroll operator, I want tax computed with the same cumulative bands as the COBOL program, so that every employee is taxed identically after the migration.

#### Acceptance Criteria

1. WHILE Gross is less than or equal to 1000.00, THE Translation SHALL compute Raw_Tax as Gross × 0.10.
2. WHILE Gross is greater than 1000.00 and less than or equal to 4000.00, THE Translation SHALL compute Raw_Tax as 100.00 + (Gross − 1000.00) × 0.25.
3. WHILE Gross is greater than 4000.00, THE Translation SHALL compute Raw_Tax as 850.00 + (Gross − 4000.00) × 0.35.
4. WHEN Gross equals 1000.00, THE Translation SHALL produce Tax 100.00.
5. WHEN Gross equals 4000.00, THE Translation SHALL produce Tax 850.00.
6. FOR ALL pairs of Valid_Records where the first Gross is less than or equal to the second Gross, THE Translation SHALL produce a first Tax less than or equal to the second Tax (monotonicity property).

### Requirement 5: Tax rounding (`COMPUTE WS-TAX ROUNDED`)

**User Story:** As a payroll auditor, I want tax rounded exactly as COBOL `ROUNDED` does, so that half-cent cases match the legacy system.

#### Acceptance Criteria

1. WHEN the Translation stores Raw_Tax into Tax, THE Translation SHALL apply Half_Away_Rounding to 2 decimal places, once, at the store.
2. WHEN Gross is 10.05 (Raw_Tax 1.005), THE Translation SHALL produce Tax 1.01.
3. WHEN Gross is 0.05 (Raw_Tax 0.005), THE Translation SHALL produce Tax 0.01.
4. WHEN the Translation stores the rounded Tax, THE Translation SHALL apply the Unsigned_Store rule to the rounded value.
5. FOR ALL Valid_Records, THE Translation SHALL produce a Tax whose absolute difference from Raw_Tax is at most 0.005 (rounding bound property).

### Requirement 6: Net pay (`COMPUTE WS-NET`)

**User Story:** As a payroll operator, I want net pay computed from the stored tax exactly as the COBOL program does, so that net amounts match to the cent.

#### Acceptance Criteria

1. THE Translation SHALL compute Net from Gross minus the stored Tax, not from Raw_Tax.
2. WHEN the Translation stores Gross − Tax into Net, THE Translation SHALL apply Truncation to 2 decimal places followed by the Unsigned_Store rule.
3. FOR ALL Valid_Records, THE Translation SHALL produce Tax plus Net equal to Gross (conservation invariant).

### Requirement 7: Output format

**User Story:** As a downstream consumer of the payroll report, I want the output line byte-identical to the COBOL output, so that nothing downstream breaks.

#### Acceptance Criteria

1. THE Run_Function SHALL return an Output_Line of exactly 33 characters composed of EMP_ID, a space, the Edited_Amount of Gross, a space, the Edited_Amount of Tax, a space, and the Edited_Amount of Net.
2. THE Translation SHALL format each Edited_Amount as 5 integer digits zero-padded on the left, a literal `.`, and 2 decimal digits.
3. WHEN the Run_Function receives the Record `EMP0010001005`, THE Run_Function SHALL return `EMP001 00010.05 00001.01 00009.04`.
4. WHEN the Run_Function receives the Record `EMP0029999999`, THE Run_Function SHALL return `EMP002 99999.99 34450.00 65549.99`.
5. WHEN the Run_Function receives the Record `EMP0030000000`, THE Run_Function SHALL return `EMP003 00000.00 00000.00 00000.00`.
6. FOR ALL Valid_Records, parsing the Gross, Tax and Net Edited_Amounts out of the Output_Line with `Decimal` and re-formatting them as Edited_Amounts SHALL reproduce the Output_Line (output round-trip property).

### Requirement 8: Equivalence with the Ghost

**User Story:** As a Séance maintainer, I want the Ghost to judge the Translation, so that equivalence is proven by running the original COBOL rather than assumed.

#### Acceptance Criteria

1. FOR ALL Valid_Records, THE Run_Function SHALL return a string equal to the Ghost's standard output for the same Record with the trailing newline removed (model-based equivalence property).
2. WHEN the Diff_Tester interrogates `programs/payroll/payroll.cbl` against the Translation with 1000 generated Valid_Records, THE Diff_Tester SHALL report the Translation as resurrected with no error.
3. WHEN the Diff_Tester interrogates `programs/payroll/payroll.cbl` against the Planted_Bankers_Bug with 300 generated Valid_Records, THE Diff_Tester SHALL report the Planted_Bankers_Bug as rejected with a counterexample whose Ghost Tax exceeds the Python Tax by 0.01.
4. WHEN a commit is pushed to main or a pull request is opened, THE GitHub Actions CI workflow (`.github/workflows/ci.yml`, `engine` job) SHALL verify Requirements 8.2 and 8.3 by running `pytest -q` inside the engine Docker image (`docker run --rm -e HYPOTHESIS_PROFILE=ci seance-engine:ci pytest -q`), as the only place where the tests run.
5. IF the Ghost and the Translation disagree on any Record, THEN THE maintainer SHALL change the Translation and leave `programs/payroll/payroll.cbl` unchanged.

## Open Questions

1. **Non-numeric or short Gross.** For a Record shorter than 13 characters, `ACCEPT IN-REC` pads with spaces, so IN-GROSS contains spaces. GnuCOBOL's arithmetic on non-numeric display data is implementation-defined, and the Diff_Tester never generates such Records. This spec leaves them out of scope (Requirement 2.3 only fixes EMP_ID padding). If they should be in scope, the expected behaviour must first be captured from the Ghost through a GitHub Actions CI run (the Ghost runs only in the CI Docker image, not on the developer machine), and `engine/strategies.py` would need a strategy that generates them.
2. **Long Records.** Requirement 2.4 assumes GnuCOBOL `ACCEPT` truncates input beyond 13 characters. Confirm this against the Ghost through a GitHub Actions CI run (not on the developer machine) before writing a test for it, since the Diff_Tester does not currently generate long Records.
