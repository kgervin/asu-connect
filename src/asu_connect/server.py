"""
ASU Connect MCP server entry point.

Start with:
    python -m asu_connect.server                     # stdio (local clients)
    python -m asu_connect.server --transport http    # Streamable HTTP at http://127.0.0.1:8000/mcp

Or via the fastmcp CLI:
    fastmcp run src/asu_connect/server.py
"""
from __future__ import annotations

import argparse
import sys

# Import the shared mcp instance first — tool modules register on it
from asu_connect.app import mcp  # noqa: F401

# Import tool modules so their @mcp.tool() decorators fire against the shared instance
import asu_connect.tools.estimate_transfer_credits  # noqa: F401
import asu_connect.tools.find_programs              # noqa: F401
import asu_connect.tools.check_nondegree_options    # noqa: F401
import asu_connect.tools.start_application          # noqa: F401
import asu_connect.prompts                          # noqa: F401

def main(argv: list[str] | None = None) -> None:
    """Run over stdio (default, for local clients) or Streamable HTTP (for remote clients)."""
    parser = argparse.ArgumentParser(prog="asu-connect", description="ASU Connect MCP server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio",
                        help="stdio for local clients (default); http for remote clients such as ChatGPT")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (default: 8000)")
    args = parser.parse_args(argv)

    print(f"ASU Connect MCP server starting ({args.transport})…", file=sys.stderr)
    if args.transport == "http":
        # Streamable HTTP, served at http://<host>:<port>/mcp
        mcp.run(transport="http", host=args.host, port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
