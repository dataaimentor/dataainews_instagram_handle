#!/usr/bin/env python3
"""Run the @dataainews Python MCP server (stdio)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mcp_server.server import main
if __name__ == "__main__":
    main()
