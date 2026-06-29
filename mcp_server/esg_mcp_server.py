"""
ESG MCP Server
--------------
Exposes document tools as an MCP (Model Context Protocol) server.
The Analysis Agent can call these tools to:
  - list_reports        : list available ESG report files
  - read_report_text    : read a plain-text report
  - get_framework_info  : fetch framework requirement details

Run with:
    python mcp_server/esg_mcp_server.py

Uses the `mcp` Python SDK: pip install mcp
"""

import json
import os
import sys
from pathlib import Path

# Add parent to path so we can import utils
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp import types
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    print("[MCP Server] Warning: 'mcp' package not installed. Run: pip install mcp")

from utils.helpers import load_frameworks, build_framework_checklist

SAMPLE_REPORTS_DIR = Path(__file__).parent.parent / "sample_reports"
FRAMEWORKS_PATH = Path(__file__).parent.parent / "knowledge_base" / "frameworks.json"


def get_server():
    """Build and return the MCP server instance."""
    server = Server("esg-compliance-server")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name="list_reports",
                description="List all available ESG report files in the sample_reports directory.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            types.Tool(
                name="read_report_text",
                description="Read the text content of a specific ESG report file by filename.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "filename": {
                            "type": "string",
                            "description": "The filename of the report (e.g., 'infosys_2023.txt')"
                        }
                    },
                    "required": ["filename"]
                }
            ),
            types.Tool(
                name="get_framework_info",
                description="Get detailed information about a specific ESG framework and its requirements.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "framework": {
                            "type": "string",
                            "enum": ["BRSR", "CSRD", "SEC_Climate"],
                            "description": "The ESG framework to retrieve"
                        }
                    },
                    "required": ["framework"]
                }
            ),
            types.Tool(
                name="get_checklist",
                description="Get a flattened checklist of all requirements for a given framework.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "framework": {
                            "type": "string",
                            "enum": ["BRSR", "CSRD", "SEC_Climate"]
                        }
                    },
                    "required": ["framework"]
                }
            )
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
        """Handle tool calls from the MCP client."""

        if name == "list_reports":
            if SAMPLE_REPORTS_DIR.exists():
                files = [f.name for f in SAMPLE_REPORTS_DIR.iterdir()
                         if f.suffix in (".txt", ".pdf", ".md")]
            else:
                files = []
            return [types.TextContent(
                type="text",
                text=json.dumps({"reports": files, "directory": str(SAMPLE_REPORTS_DIR)})
            )]

        elif name == "read_report_text":
            filename = arguments.get("filename", "")
            file_path = SAMPLE_REPORTS_DIR / filename
            if not file_path.exists():
                return [types.TextContent(type="text", text=json.dumps({"error": f"File not found: {filename}"}))]
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                return [types.TextContent(type="text", text=json.dumps({
                    "filename": filename,
                    "content": content[:10000],  # cap at 10k chars for context
                    "truncated": len(content) > 10000
                }))]
            except Exception as e:
                return [types.TextContent(type="text", text=json.dumps({"error": str(e)}))]

        elif name == "get_framework_info":
            framework = arguments.get("framework", "BRSR")
            frameworks = load_frameworks()
            fw = frameworks.get(framework, {})
            return [types.TextContent(type="text", text=json.dumps({
                "framework": framework,
                "full_name": fw.get("full_name", ""),
                "jurisdiction": fw.get("jurisdiction", ""),
                "mandatory_for": fw.get("mandatory_for", ""),
                "sections": list(fw.get("sections", {}).keys())
            }))]

        elif name == "get_checklist":
            framework = arguments.get("framework", "BRSR")
            checklist = build_framework_checklist(framework)
            return [types.TextContent(type="text", text=json.dumps({
                "framework": framework,
                "total_requirements": len(checklist),
                "checklist": checklist
            }))]

        else:
            return [types.TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    return server


async def main():
    server = get_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    if not MCP_AVAILABLE:
        print("Install the MCP SDK: pip install mcp")
        sys.exit(1)
    import asyncio
    asyncio.run(main())
