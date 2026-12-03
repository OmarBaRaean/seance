"""seance-mcp: the ghost's tools for Kiro.

Kiro (or any MCP client) uses these to check a translation against the original
COBOL without Docker, Python or GnuCOBOL on the developer's machine:

    list_programs  programs in the repo, their record layouts and translations
    parse_pic      what a PIC clause holds
    run_cobol      ask the ghost: what does the COBOL print for this input?
    run_python     what does a translation print for this input?
    run_diff       hold a séance: generated inputs, COBOL vs Python, shrunk counterexample

Served two ways:
  * remotely, mounted at /mcp inside the engine API (engine/api.py), which is
    how Kiro on a machine without Python uses it;
  * locally over stdio with `python -m mcp_server` (needs GnuCOBOL installed).
"""

from __future__ import annotations

import anyio
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings

from engine import service

INSTRUCTIONS = """\
Séance checks that a Python translation behaves exactly like the original COBOL.
The COBOL program is always right. Typical loop: call run_diff with the program
name and your draft translation's source in `python`. If the verdict is
REJECTED, read the counterexample (input, COBOL output, Python output), fix the
Python, and call run_diff again until it is RESURRECTED. Use run_cobol to ask
what the COBOL prints for one specific input."""

mcp = MCPServer("seance-mcp", instructions=INSTRUCTIONS, version="0.2.0")


async def _call(fn, *args, **kwargs):
    """Run a blocking engine call off the event loop; BadRequest becomes a ToolError the caller can read."""
    try:
        return await anyio.to_thread.run_sync(lambda: fn(*args, **kwargs))
    except service.BadRequest as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
async def list_programs() -> list[dict]:
    """List the COBOL programs in the repo with their input record layout and known translations."""
    return await _call(service.list_programs)


@mcp.tool()
async def parse_pic(pic: str) -> dict:
    """Explain a COBOL PIC clause such as "S9(5)V99" or "X(6)": kind, sign, digits, width, max value."""
    return await _call(service.describe_pic, pic)


@mcp.tool()
async def run_cobol(record: str, program: str | None = None, cobol: str | None = None) -> dict:
    """Run the original COBOL (the ghost) on one input record and return what it prints.

    Give `program` (a folder name under programs/, e.g. "payroll") or `cobol` (source text).
    `record` is the exact fixed-width input line, without a newline.
    """
    return await _call(service.run_cobol, record, program, cobol)


@mcp.tool()
async def run_python(record: str, python: str | None = None, translation: str | None = None) -> dict:
    """Run a Python translation's run(record) on one input in a sandbox and return its output.

    Give `python` (the translation's full source text) or `translation`
    (a repo path such as "programs/payroll/payroll.py").
    """
    return await _call(service.run_python, record, translation, python)


@mcp.tool()
async def run_diff(
    program: str | None = None,
    python: str | None = None,
    translation: str | None = None,
    cobol: str | None = None,
    examples: int = 300,
) -> dict:
    """Hold a séance: run the COBOL and the Python on `examples` generated inputs (max 1000).

    Inputs come from the COBOL PIC declarations, biased toward zero, maximum and
    half-cent values. Returns `resurrected` (true if every input agreed) or the
    shrunk counterexample with both outputs and a one-line `summary`.

    Give the COBOL as `program` (e.g. "payroll") or `cobol` (source text), and the
    translation as `python` (full source text of a draft) or `translation` (a repo
    path). With only `program`, the repo's programs/<name>/<name>.py is judged.
    """

    def judged() -> dict:
        if not service.diff_slots.acquire(timeout=120):
            raise service.BadRequest("another séance is in progress; try again in a minute")
        try:
            return service.run_diff(program, cobol, translation, python, examples)
        finally:
            service.diff_slots.release()

    return await _call(judged)


def http_app():
    """Streamable-HTTP app serving MCP at /mcp (mounted by engine/api.py)."""
    return mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        # Hosted behind Render's proxy under its own domain; the API checks the token instead.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
