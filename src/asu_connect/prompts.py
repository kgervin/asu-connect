"""
MCP prompts: user-selected starting points (shown by clients, e.g. as slash commands).

Prompts are user-controlled in MCP, so a student explicitly picks one. That keeps every
conversation student-initiated.
"""
from __future__ import annotations

from asu_connect.app import mcp


@mcp.prompt(
    name="get_ready_to_apply",
    title="Get ready to apply to ASU",
    description="Find the right ASU application, check how your past courses may transfer, and get a link to start.",
)
def get_ready_to_apply() -> str:
    """Guide the assistant through ASU Connect's tools in a student-led order."""
    return (
        "I want to get ready to apply to Arizona State University. Use the ASU Connect tools "
        "and follow these rules:\n"
        "1. Ask me one question at a time: whether I want a degree or just classes, whether I "
        "already have a bachelor's degree, whether I've taken college courses before, online or "
        "campus, and whether my employer offers an education benefit. Skip anything I've already said.\n"
        "2. Call start_application with my answers and show me the application to use, the "
        "steps, the checklist and the link.\n"
        "3. If I've taken college courses, offer to check them with estimate_transfer_credits. "
        "Use only courses I give you or have already shared; never invent courses, credits or grades.\n"
        "4. Show the disclaimer and source from each tool, and point out anything flagged as "
        "sample data or still to be confirmed.\n"
        "5. Don't submit anything for me. I'll finish on ASU's site."
    )
