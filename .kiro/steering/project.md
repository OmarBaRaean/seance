---
inclusion: always
---

# Séance: project context

Séance brings legacy COBOL programs into Python with AI, then proves each
translation correct by running the original COBOL (compiled with GnuCOBOL) as a
"ghost" that judges every output the Python gives.

## Pieces
- `engine/`: Python 3.12. PIC parser → Hypothesis strategies, ghost runner
  (`ghost.py`, sandboxed), diff tester, SARIF writer, FastAPI app.
- `mcp_server/`: `seance-mcp`, exposing `parse_pic`, `run_cobol`, `run_python`, `run_diff`.
- `board/`: Next.js + TypeScript + Tailwind Ouija-board UI, live results over SSE.
- `programs/<name>/`: `<name>.cbl` (the original, source of truth) and
  `<name>.py` (the resurrected translation).
- `programs/planted/`: deliberately broken translations, one per COBOL trap.
  Answer key in `programs/PLANTED.md`.
- `docs/eval-log.md`: one row per evaluation run.

## Rules
- The COBOL program is always right. If Python and COBOL disagree, fix the Python.
- Never edit a `.cbl` file to make a test pass.
- Money is `decimal.Decimal`, never `float`.
- The ghost runner must keep its sandbox: timeout, rlimits, temp dir, `shell=False`,
  minimal env. Do not remove these.
- Supported PIC shapes only: `9(n)`, `S9(n)`, `9(n)V9(m)`, `S9(n)V9(m)`, `X(n)`.
  Anything else raises a clear "the spirits are silent" error.
- Tests run inside the Docker image (`docker run seance-engine pytest -q`).
- This development machine has no Docker, Python or `cobc`. Do not try to run
  tests locally. Verify by pushing to `main` and reading the CI `engine` job, or
  by calling the `seance-mcp` tools (`run_diff`), which run on the deployed engine.
- `.kiro/` stays at the repo root and is never gitignored.
