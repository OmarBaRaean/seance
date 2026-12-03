# Planted bugs: the ghost's answer key

Each file in `programs/planted/` is a deliberately broken Python translation with
exactly one bug, one per COBOL trap in `.kiro/steering/cobol-semantics.md`.
`tests/test_planted.py` asserts the diff tester **fails** on every one
(a mutation test of the ghost), and that a correct reference translation of each
program passes.

Results below: `python -m engine.diff_tester --cobol <program> --python <bug> --examples 1000 --seed 0`.
"Caught after" is how many generated inputs it took; the input shown is after shrinking.

| # | Trap | File | Program | Bug | Shrunk input | COBOL | Python | Caught after |
|---|---|---|---|---|---|---|---|---|
| 1 | No floats | `planted/p1_float.py` | payroll | tax arithmetic in `float` | gross 4.35 | tax 0.44 | tax 0.43 | ✅ 52 inputs |
| 2 | `ROUNDED` = half away from zero | `planted/p2_bankers.py` | payroll | `round()` (half to even) | gross 0.05 | tax 0.01 | tax 0.00 | ✅ 3 inputs |
| 3 | No `ROUNDED` = truncate | `planted/p3_rounds.py` | loan_interest | rounds half up instead of truncating | principal 11.25, rate 0.5334% | interest 0.00 | interest 0.01 | ✅ 17 inputs |
| 4 | Implied decimal `V` | `planted/p4_implied_v.py` | payroll | reads `0000001` as 1.00, not 0.01 | gross 0.01 | `00000.01` | `00001.00` | ✅ 3 inputs |
| 5 | Silent overflow | `planted/p5_overflow.py` | invoice_totals | keeps all digits of `PIC 9(7)V99` subtotal | qty 1611 × 31036.63 | subtotal `0000010.93` | `OVERFLOW` | ✅ 19 inputs |
| 6 | Unsigned drops sign | `planted/p6_sign.py` | invoice_totals | keeps the minus sign in `PIC 9(6)V99` | discount 0.01 > subtotal 0 | `000000.01` | `-00000.01` | ✅ 9 inputs |
| 7 | Fixed-width records | `planted/p7_padding.py` | payroll | no zero padding, ID stripped | gross 0.00, blank ID | `       00000.00 …` | ` 0.00 0.00 0.00` | ✅ 1 input |

**Score:** 7 / 7

Note on #5: 1611 × 31,036.63 = 49,999,010.93. COBOL keeps only the low 7 integer
digits of the subtotal (`0000010.93`), so the total fits and no `ON SIZE ERROR`
fires. The translation keeps all digits and wrongly reports `OVERFLOW`.
