# Implementation Plan: payroll-translation

## Overview

Implement `programs/payroll/payroll.py`, the Python translation of
`programs/payroll/payroll.cbl`, as a standard-library module exposing
`run(record: str) -> str`. Then add example tests, Hypothesis property tests
(Properties 1–7) and differential tests against the Ghost (Property 8, plus the
planted banker's-rounding rejection), and make sure the GitHub Actions `engine`
job runs all of them.

Execution constraints for every task:

- Tests run only in GitHub Actions CI (`.github/workflows/ci.yml`, `engine` job,
  `seance-engine:ci` image). This machine cannot run Docker. No task runs `pytest`,
  `docker`, `cobc` or the Diff_Tester locally; verification means pushing the branch
  or opening a PR and reading the `engine` job result.
- Never edit `programs/payroll/payroll.cbl` or any other `.cbl` file. If the Ghost
  and the Translation disagree, change the Translation.
- All numeric values are `decimal.Decimal` built from `str` or `int`, never `float`.
- Do not modify `engine/ghost.py` or its sandbox (timeout, rlimits, temp dir,
  `shell=False`, minimal env).

## Tasks

- [ ] 1. Implement the Translation `programs/payroll/payroll.py`
  - [ ] 1.1 Create the module skeleton with constants and store/edit helpers
    - Module docstring naming `programs/payroll/payroll.cbl` as the source and listing traps 1–7 from `cobol-semantics.md`
    - Import only standard-library modules (`sys`, `decimal`)
    - Business-rule constants built from strings: `CENT`, `BAND_1_LIMIT`, `BAND_2_LIMIT`, `RATE_1`, `RATE_2`, `RATE_3`, `BAND_2_BASE`, `BAND_3_BASE`
    - Field-layout constants with the COBOL name and PIC in a comment (`EMP_ID_WIDTH  # IN-EMP-ID PIC X(6)`, `GROSS_DIGITS  # IN-GROSS PIC 9(5)V99`, `GROSS_SCALE`, `FIELD_INT_DIGITS  # WS-TAX / WS-NET PIC 9(5)V99`)
    - `_store_unsigned(value, rounding)`: quantize to `CENT` with the given rounding mode, drop the sign, keep integer part modulo `10**5`
    - `_edit(value)`: `PIC 9(5).99` edited amount, 5 zero-padded integer digits, literal `.`, 2 decimal digits
    - _Requirements: 1.4, 1.5, 1.6, 1.7, 3.1, 3.2, 5.4, 6.2, 7.2_

  - [ ] 1.2 Implement `_tax_bands`, `run` and the script entry point
    - `_tax_bands(gross)`: exact Raw_Tax using the `<= 1000.00` / `<= 4000.00` / else cascade, no intermediate rounding
    - `run(record)`: `emp_id = record[0:6].ljust(6)`, `gross = Decimal(int(record[6:13])) / 100`, `tax = _store_unsigned(raw_tax, ROUND_HALF_UP)`, `net = _store_unsigned(gross - tax, ROUND_DOWN)`, return the 33-character line with no trailing newline
    - `if __name__ == "__main__":` read one line from stdin, strip the trailing newline, print `run(line)`
    - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 2.4, 3.3, 4.1, 4.2, 4.3, 5.1, 6.1, 7.1_

  - [ ]* 1.3 Write example and structural tests in `tests/test_payroll_examples.py`
    - Golden records: `EMP0010001005`, `EMP0029999999`, `EMP0030000000` (7.3–7.5) and the 2.2 decode case
    - Band boundaries: Gross 1000.00 → Tax 100.00, Gross 4000.00 → Tax 850.00 (4.4, 4.5)
    - Half-cent cases: Gross 10.05 → Tax 1.01, Gross 0.05 → Tax 0.01 (5.2, 5.3)
    - Short EMP_ID padding and long-record slicing of `run` itself (2.3, 2.4); do not assert Ghost agreement for long records (Open Question 2)
    - Script entry point via `subprocess.run([sys.executable, path], input=..., shell=False)` prints `run(line)` plus one newline (1.3)
    - Static checks with `ast`: only standard-library imports, no `float` literals or `float(` calls, `run` is exposed (1.1, 1.4, 3.2)
    - _Requirements: 1.1, 1.3, 1.4, 2.2, 2.3, 2.4, 3.2, 4.4, 4.5, 5.2, 5.3, 7.3, 7.4, 7.5_

- [ ] 2. Checkpoint: verify the Translation in CI
  - Commit, push the branch and open (or update) a pull request. Check that the GitHub Actions `engine` job passes, including `pytest -q` and the `python -m engine.diff_tester --all --examples 1000` ghost check, which now discovers `programs/payroll/payroll.py`. Do not run tests or Docker locally. If the job fails, fix the Translation, never the `.cbl`. Ask the user if questions arise.

- [ ] 3. Property-based tests in `tests/test_payroll_properties.py`
  - [ ]* 3.1 Create the test module and write the EMP_ID passthrough property
    - Build the record strategy once at module level: `record_strategy(parse_program(ROOT / "programs/payroll/payroll.cbl"))`, load `run` with `engine.diff_tester.load_translation`
    - Tag: `# Feature: payroll-translation, Property 1: EMP_ID passes through unchanged`
    - Assert `run(record)[0:6] == record[0:6]`
    - **Property 1: EMP_ID passes through unchanged**
    - **Validates: Requirements 2.1**

  - [ ]* 3.2 Write the input record round-trip property
    - Decode with `engine.strategies.decode_record`, re-encode EMP_ID plus Gross × 100 zero-padded to 7 digits, compare with the original record
    - **Property 2: Input record round-trip**
    - **Validates: Requirements 2.2, 2.5**

  - [ ]* 3.3 Write the tax monotonicity property
    - Draw two records, order them by Gross, assert the parsed Tax columns (16–24) are ordered the same way
    - **Property 3: Tax is monotonic in Gross**
    - **Validates: Requirements 4.6**

  - [ ]* 3.4 Write the tax rounding property
    - Compute the exact Raw_Tax in the test from the band formulas, assert `Tax == raw_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` and `abs(Tax - raw_tax) <= Decimal("0.005")`
    - **Property 4: Tax is Raw_Tax rounded half away from zero, once, at the store**
    - **Validates: Requirements 5.1, 5.5**

  - [ ]* 3.5 Write the conservation property
    - Parse Gross, Tax and Net from the output line, assert `Tax + Net == Gross`
    - **Property 5: Conservation of Gross across Tax and Net**
    - **Validates: Requirements 6.1, 6.2, 6.3**

  - [ ]* 3.6 Write the output line shape property
    - Assert length 33, no `\n`, spaces at indexes 6, 15 and 24, each 8-character amount matches `^\d{5}\.\d{2}$`
    - **Property 6: Output line shape and length**
    - **Validates: Requirements 1.2, 5.4, 7.1, 7.2**

  - [ ]* 3.7 Write the output amount round-trip property
    - Parse the three amounts with `Decimal`, re-format each as a `PIC 9(5).99` edited amount, rebuild the line, compare with the original
    - **Property 7: Output amount round-trip**
    - **Validates: Requirements 7.6**

- [ ] 4. Differential tests against the Ghost in `tests/test_payroll_ghost.py`
  - [ ] 4.1 Write the model-based equivalence test
    - Tag: `# Feature: payroll-translation, Property 8: Model-based equivalence with the Ghost`
    - `v = interrogate(root / "programs/payroll/payroll.cbl", root / "programs/payroll/payroll.py", examples=1000)`; assert `v.error is None`, `v.resurrected` (with `v.summary()` as the message) and `v.inputs_tried == 1000`
    - **Property 8: Model-based equivalence with the Ghost**
    - **Validates: Requirements 8.1, 8.2**

  - [ ] 4.2 Write the planted banker's-rounding rejection test
    - `v = interrogate(root / "programs/payroll/payroll.cbl", root / "programs/planted/p2_bankers.py", examples=300)`; assert `v.error is None`, `not v.resurrected`, and Ghost Tax minus Python Tax (columns 16–24) equals `Decimal("0.01")`
    - _Requirements: 8.3_

- [ ] 5. Wire the payroll tests into GitHub Actions CI
  - [ ] 5.1 Update `.github/workflows/ci.yml` `engine` job
    - Keep the existing `docker run --rm -e HYPOTHESIS_PROFILE=ci seance-engine:ci pytest -q` step (it collects the new `tests/test_payroll_*.py` files) and the `--all --examples 1000` ghost check (it discovers `payroll.py` beside `payroll.cbl`)
    - Rename the pytest step so it names the payroll translation tests; add no new local or Docker steps outside CI
    - Confirm `.dockerignore` does not exclude `programs/` or `tests/` (no change expected)
    - _Requirements: 8.4_

- [ ] 6. Final checkpoint: verify everything in CI
  - Commit, push the branch and open (or update) the pull request. Check that the GitHub Actions `engine` job passes: `pytest -q` with `HYPOTHESIS_PROFILE=ci` (all payroll example, property and differential tests) and the ghost check step. Read failures and shrunk counterexamples from the job log and the `ghost-sarif` artifact. Do not run tests or Docker locally. Fix the Translation on any disagreement and leave `payroll.cbl` unchanged. Ask the user if questions arise.
  - _Requirements: 8.4, 8.5_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The differential tests (4.1, 4.2) are not optional because they are the acceptance criteria for Requirements 8.2 and 8.3.
- Property tests reuse `engine.strategies.record_strategy` and the profiles in `tests/conftest.py` (`dev` 100 examples, `ci` 1000); CI uses the `ci` profile.
- Tests that need the Ghost (4.1, 4.2) compile COBOL with `cobc`, which exists only in the `seance-engine:ci` image, so they are verified only in the CI `engine` job.
- Requirement 8.5 is a governance rule and is enforced through the checkpoints, not by a test.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["2"] },
    { "id": 4, "tasks": ["3.1", "4.1", "5.1"] },
    { "id": 5, "tasks": ["3.2", "4.2"] },
    { "id": 6, "tasks": ["3.3"] },
    { "id": 7, "tasks": ["3.4"] },
    { "id": 8, "tasks": ["3.5"] },
    { "id": 9, "tasks": ["3.6"] },
    { "id": 10, "tasks": ["3.7"] },
    { "id": 11, "tasks": ["6"] }
  ]
}
```
