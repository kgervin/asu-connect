"""
Tool: start_application

Routes a student to the right ASU application and hands them off with a tracked link.
The student finishes on ASU's site; this tool never submits anything or collects personal data.
All routes and URLs come from the versioned application_routes.json data file.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from asu_connect.middleware import ValidationError, check_rate_limit, log_call, validate_input
from asu_connect.response import clarify, err, ok
from asu_connect.app import mcp

_DATA_FILE = Path(__file__).parent.parent.parent.parent / "data" / "application_routes.json"

_GOALS = {"degree", "classes_only"}
_MODALITIES = {"online", "campus"}


def _load_routes() -> dict[str, Any]:
    with open(_DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def _tracked(url: str, tracking: dict[str, str]) -> str:
    """Append UTM parameters so ASU analytics can count arrivals from ASU Connect."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query.update(tracking)
    return urlunsplit(parts._replace(query=urlencode(query)))


def _route_key(goal: str, has_bachelors: bool) -> str:
    if goal == "degree":
        return "graduate_degree" if has_bachelors else "undergraduate_degree"
    return "nondegree_with_bachelors" if has_bachelors else "nondegree_without_bachelors"


@mcp.tool()
def start_application(
    goal: str | None = None,
    has_bachelors: bool | None = None,
    attended_college_before: bool | None = None,
    modality: str | None = None,
    employer_program: str | None = None,
    client_id: str = "anonymous",
) -> dict[str, Any]:
    """
    Send a student to the right ASU application, with what to prepare and a link to start.

    Use this tool only when the student asks how or where to apply, or asks to start an
    application. Do not use it to prompt a student who hasn't asked.

    Ask the student for anything you don't know. Never guess whether they hold a degree.
    No name, email, ID or transcript is needed: the student signs in and applies on ASU's site.

    Args:
        goal: "degree" to pursue a degree, or "classes_only" to take classes without a degree.
        has_bachelors: Whether the student already holds a bachelor's degree.
        attended_college_before: Whether the student has taken college courses before
                                 (decides the transfer steps and the transcript reminder).
        modality: "online" or "campus". Leave blank if the student hasn't said.
        employer_program: An employer education benefit the student mentioned, e.g. "starbucks".
        client_id: Optional identifier for rate-limiting.

    Returns:
        The application to use, a tracked link to start it, steps, a checklist, and the
        basis for the route (a public ASU page, or unconfirmed and to be checked with ASU Admission).
    """
    routes = _load_routes()

    # ── Ask for what decides the route (never guess) ─────────────────────────
    goal_norm = (goal or "").strip().lower().replace(" ", "_").replace("-", "_")
    if goal_norm not in _GOALS:
        log_call("start_application", "clarification_needed")
        return clarify(
            question="Do you want to earn a degree at ASU, or take classes without pursuing a degree?",
            why="Degree-seeking and nondegree students start from different ASU application pages.",
            options=["Earn a degree", "Take classes without a degree"],
            source=routes["source_url"],
        )
    if has_bachelors is None:
        log_call("start_application", "clarification_needed")
        return clarify(
            question="Do you already have a bachelor's degree?",
            why="Students with a bachelor's degree use the graduate application; others use the undergraduate application.",
            options=["Yes, I have a bachelor's degree", "No, not yet"],
            source=routes["source_url"],
        )

    # ── Validate inputs ──────────────────────────────────────────────────────
    try:
        validate_input({"goal": goal_norm, "client_id": client_id})
        if modality is not None:
            validate_input({"modality": modality})
        if employer_program is not None:
            validate_input({"employer_program": employer_program})
        check_rate_limit(client_id)
    except ValidationError as exc:
        log_call("start_application", "validation_error")
        return err(str(exc), "Check your input and try again.", routes["contact_url"])

    modality_norm = (modality or "").strip().lower()
    if modality_norm not in _MODALITIES:
        modality_norm = ""

    # ── Choose the route and start page ──────────────────────────────────────
    key = _route_key(goal_norm, has_bachelors)
    route = routes["routes"][key]
    start_url = route["start_url"]
    if key == "undergraduate_degree" and attended_college_before:
        start_url = route["transfer_start_url"]
    elif goal_norm == "degree" and modality_norm == "online":
        start_url = route["online_start_url"]
    tracked_url = _tracked(start_url, routes["tracking"])

    # ── Checklist and steps ──────────────────────────────────────────────────
    checklist: list[str] = []
    if attended_college_before or has_bachelors:
        checklist.append(f"{routes['transcripts']['rule']} How to send them: {routes['transcripts']['url']}")

    steps = [f"Open {tracked_url} and follow the steps for the {route['label'].lower()}."]
    if key == "undergraduate_degree" and attended_college_before:
        steps.append("Follow the transfer student steps on that page, including sending transcripts.")
    steps.append("Sign in or create your ASU account on ASU's site when the application asks.")

    partner = None
    program_key = (employer_program or "").strip().lower()
    if program_key:
        partner = routes["employer_programs"].get(program_key)
        if partner:
            steps.insert(0, f"Review the {partner['label']} first at {partner['url']}.")
        else:
            steps.append(
                f"Ask your employer's benefits team or ASU at {routes['contact_url']} "
                "whether your employer program applies."
            )

    flags: list[str] = []
    if route["basis"] == "unconfirmed":
        flags.append(
            f"ASU's public pages don't say which application to use in your case. "
            f"Confirm with ASU Admission at {routes['contact_url']} before you start."
        )

    log_call("start_application", "ok")
    return ok(
        bottom_line=f"Use the {route['label']}: start at {tracked_url}",
        summary=(
            f"Based on what you shared, the {route['label'].lower()} fits you. "
            "You finish and submit it on ASU's site."
        ),
        data={
            "route": key,
            "application": route["label"],
            "start_url": tracked_url,
            "application_url": route["application_url"],
            "steps": steps,
            "checklist": checklist,
            "employer_program": partner,
            "route_basis": route["basis"],
            "route_source": route["source"],
            "flags": flags,
        },
        source=routes["source_url"],
        next_steps=[
            f"Open {tracked_url} to start.",
            *([f"Request official transcripts now: {routes['transcripts']['url']}"] if checklist else []),
            f"Contact ASU Admission at {routes['contact_url']} with questions.",
        ],
        data_version=routes["data_version"],
    )
