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
docker run --rm seance-engine python -m engine.ghost programs/hello/hello.cbl   # THE SPIRITS ARE LISTENING
docker run --rm seance-engine pytest -q    # engine, API and sandbox tests
docker run --rm seance-engine python -m engine.ghost programs/payroll/payroll.cbl EMP0010001005
# -> EMP001 00010.05 00001.01 00009.04
docker run --rm seance-engine python -m engine.diff_tester --cobol programs/payroll/payroll.cbl \
    --python programs/planted/p2_bankers.py --examples 1000
# -> 👻 payroll: REJECTED ... shrunk to gross 0.05: COBOL tax 0.01, Python 0.00
```

### Engine API

The image's default command starts the API on `$PORT` (default 8000). Open `/` for the
Ouija board: pick a program and a translation (the repo's own, or a planted bug) and
watch the ghost judge it live.

```bash
docker run --rm -p 8000:8000 -e SEANCE_TOKEN=change-me seance-engine
curl localhost:8000/health
curl -N "localhost:8000/api/diff/stream?program=payroll&translation=programs/planted/p2_bankers.py&examples=1000"
```

| Endpoint | What |
|---|---|
| `GET /api/programs` | programs, their input record layout, known translations |
| `POST /api/pic` | explain a PIC clause |
| `POST /api/cobol/run` | run the original COBOL on one record |
| `POST /api/python/run` | run a translation on one record (sandboxed) |
| `POST /api/diff` | hold a séance, return the verdict |
| `GET /api/diff/stream` | the same, as Server-Sent Events with live progress (used by the board) |
| `POST /api/diff/stream` | the same events for any pair, including pasted COBOL and Python (`cobol`, `python` fields; needs `Authorization: Bearer $SEANCE_TOKEN`). The board's "Your own pair" panel uses it |
| `/mcp` | `seance-mcp` over streamable HTTP |

Repo programs and translations are open. Uploaded source (`cobol` or `python`
fields) and `/mcp` need `Authorization: Bearer $SEANCE_TOKEN`; without the
variable set they are switched off. Every Python translation runs in a separate
process with a timeout and CPU, memory and file-size limits
(`engine/py_sandbox.py`), and the container runs as a non-root user.

### seance-mcp in Kiro

`seance-mcp` exposes `list_programs`, `parse_pic`, `run_cobol`, `run_python` and
`run_diff`. It runs inside the deployed engine, so Kiro can check a draft
translation against the real COBOL from a machine with no Python, Docker or
GnuCOBOL. `.kiro/settings/mcp.json` points at the hosted `/mcp` endpoint and
reads the token from the `SEANCE_TOKEN` environment variable. With GnuCOBOL
installed locally, `python -m mcp_server` serves the same tools over stdio.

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
| `.kiro/agents/the-medium.md` | The Medium: Kiro agent that translates and loops on `run_diff` |
| `.kiro/settings/mcp.json` | `seance-mcp` server config (remote) |
| `engine/` | PIC parser, strategies, ghost runner, diff tester, Python sandbox, API |
| `mcp_server/` | `seance-mcp` |
| `board/` | Ouija-board web UI: one static page, served by the engine at `/` |
| `programs/` | sample COBOL programs and their resurrected Python |
| `docs/eval-log.md` | one row per evaluation run |

## How Kiro was used

*(Filled in day 13: specs, steering, hooks, The Medium agent, MCP, property-based testing.)*

## License

MIT
