"""Run seance-mcp locally over stdio: python -m mcp_server (needs GnuCOBOL)."""

from mcp_server.server import mcp

mcp.run("stdio")
