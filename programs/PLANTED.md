# Planted bugs: the ghost's answer key

Each file in `programs/planted/` is a deliberately broken Python translation with
exactly one bug, one per COBOL trap in `.kiro/steering/cobol-semantics.md`.
`tests/test_planted.py` asserts the diff tester **fails** on every one
(a mutation test of the ghost).

| # | Trap | File | Bug | Input that should expose it | Caught? |
|---|---|---|---|---|---|
| 1 | No floats | `planted/p1_float.py` | money held as `float` | | ☐ |
| 2 | `ROUNDED` half away from zero | `planted/p2_bankers.py` | uses `round()` (half to even) | shrunk to gross `0.05` (tax 0.005 → COBOL 0.01, Python 0.00) | ✅ after 6 inputs |
| 3 | Truncation without `ROUNDED` | `planted/p3_rounds.py` | rounds instead of truncating | | ☐ |
| 4 | Implied decimal `V` | `planted/p4_implied_v.py` | reads `0001005` as 1005 | | ☐ |
| 5 | Silent overflow | `planted/p5_overflow.py` | keeps all digits instead of dropping high-order ones | | ☐ |
| 6 | Unsigned drops sign | `planted/p6_sign.py` | keeps negative sign in `PIC 9` field | | ☐ |
| 7 | Fixed-width records | `planted/p7_padding.py` | no zero/space padding | | ☐ |

**Score:** 1 / 7
