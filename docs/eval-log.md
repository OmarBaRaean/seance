# Eval log

One row per run. Evidence for the "how well did Kiro work" part of the write-up.

| Date | Change | Program | Prompt (naive/steered) | Planted bugs caught | Inputs | Mismatches | Duration |
|---|---|---|---|---|---|---|---|
| 2026-11-29 | Repo scaffold; ghost runner + sandbox; payroll.cbl known answers | payroll | n/a | n/a | 6 fixed | 0 | 2 s |
| 2026-11-29 | PIC parser, strategies, diff tester, SARIF | payroll | reference (engine test fixture) | 1/1 written (p2 banker's rounding, caught after 6 inputs) | 10,000 | 0 | 68 s |
