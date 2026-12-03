# Séance

*Let the old code keep the new code honest.*

Séance brings legacy COBOL into Python with AI, then proves the translation
**behaves the same** as the original. Test inputs are generated straight from
COBOL's own `PIC` field declarations, and the original program runs as a ghost
(via GnuCOBOL) that judges every answer the new code gives. Any difference is
shrunk to a single input line, reported as SARIF, and fails the build in CI.

Built for the **Kiroween 2026** hackathon, Frankenstein category.

## Why

AI is already good at translating COBOL. We gave `programs/payroll/payroll.cbl`
to Claude Opus 5.5, Sonnet 5.5 and Haiku 5.5 in Kiro, with no spec and no
steering, and all three handled COBOL's `ROUNDED` correctly. But a translation
that *looks* right is not proof, and payroll, banking and billing code needs
proof before the COBOL can be switched off.

Séance makes that proof systematic: thousands of generated inputs (biased
toward zeros, maximums and half-cent values), the real COBOL as the judge, and
a pass/fail gate in CI. It also surfaces behaviour nobody wrote down. For
example, when the gross field contains spaces, GnuCOBOL computes a different
tax than the Opus and Sonnet translations, and the Haiku one stops with an
error.

## Quick start

```bash
docker build -t seance-engine .
docker run --rm seance-engine              # prints: THE SPIRITS ARE LISTENING
docker run --rm seance-engine pytest -q    # ghost runner + payroll tests
docker run --rm seance-engine python -m engine.ghost programs/payroll/payroll.cbl EMP0010001005
# -> EMP001 00010.05 00001.01 00009.04
```

Without Docker (Linux / WSL with GnuCOBOL installed):

```bash
pip install -r requirements.txt
pytest -q
```

## Layout

| Path | What |
|---|---|
| `.kiro/steering/` | COBOL semantics, translation style, project rules |
| `.kiro/specs/` | engine spec + reverse-engineered spec per program |
| `.kiro/hooks/` | ghost check on save |
| `.kiro/settings/mcp.json` | `seance-mcp` server config |
| `engine/` | PIC parser, strategies, ghost runner, diff tester, API |
| `mcp_server/` | `seance-mcp` |
| `board/` | Ouija-board web UI (Next.js) |
| `programs/` | sample COBOL programs and their resurrected Python |
| `docs/eval-log.md` | one row per evaluation run |

## How Kiro was used

*(Filled in day 13: specs, steering, hooks, The Medium agent, MCP, property-based testing.)*

## License

MIT
