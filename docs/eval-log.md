# Eval log

One row per run. Evidence for the "how well did Kiro work" part of the write-up.

| Date | Change | Program | Prompt (naive/steered) | Planted bugs caught | Inputs | Mismatches | Duration |
|---|---|---|---|---|---|---|---|
| 2026-11-29 | Repo scaffold; ghost runner + sandbox; payroll.cbl known answers | payroll | n/a | n/a | 6 fixed | 0 | 2 s |
| 2026-11-29 | PIC parser, strategies, diff tester, SARIF | payroll | reference (engine test fixture) | 1/1 written (p2 banker's rounding, caught after 6 inputs) | 10,000 | 0 | 68 s |
| 2026-12-03 | Naive Kiro (no spec, no steering, hint comments removed), Opus 5.5 / Sonnet 5.5 / Haiku 5.5 | payroll | naive | n/a | 3,013 gross + 500 IDs each (Claude, local GnuCOBOL 3.1.2) | 0 / 0 / 0 (Haiku is strict about record length) | n/a |
| 2026-12-03 | API, seance-mcp, Python sandbox; planted bugs p1, p3–p7; loan/invoice references | payroll, loan_interest, invoice_totals | reference (engine test fixtures) | **7/7** (caught after 1–52 inputs) | 1,000 per bug, 5,000 per reference | 0 for references | ~30 s per 5,000 |
