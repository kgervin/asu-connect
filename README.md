# ASU Connect

An MCP server that lets any AI agent answer trusted questions about Arizona State University
programs, transfer credit, and non-degree classes — using governed, source-cited, mock data.

> **EdPlus at Arizona State University** · Enrollment tools · Prototype  
> **Users:** Enrollment and success coaches first, then prospective and transfer students  
> **Data:** Public/mock only until governance approval. Student course history comes only from the student.

---

## What it does

Instead of every university building its own chatbot, ASU Connect exposes governed tools that a
student's existing AI assistant can request, plus one prompt the student can pick to get started:

| Tool | What it answers |
|------|----------------|
| `start_application` | "Which ASU application do I use, and what do I need?" Routes the student and hands off with a tracked link; the student applies on ASU's site |
| `estimate_transfer_credits` | "How do the courses I've taken line up with ASU transfer rules?" (uses the student's own course list; asks for it if missing) |
| `find_programs` | "Which online ASU degree programs match my goals?" |
| `check_nondegree_options` | "What class can I take next term without applying, and what will it cost?" |

| Prompt | What it does |
|--------|--------------|
| `get_ready_to_apply` | Student-selected starting point: asks a few questions one at a time, then uses `start_application` and, if they've taken college courses, `estimate_transfer_credits` |

> **Prototype data.** Application routes and URLs were checked against live ASU pages (December 2026).
> Program, class and course-equivalency data are mock or sample values and are labeled as such in every response.

Every response includes a plain-English summary, itemized data, a source URL, a disclaimer, and
action-first next steps — so the agent can relay accurate, cited answers directly to the student.

### How a tool request works

The model never runs ASU Connect code. It **requests** a tool; the assistant app's MCP client
**executes** that request against this server and hands the result back to the model.

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    box Assistant app (Claude Desktop, Bob, ChatGPT…)
        participant M as Model
        participant C as MCP client
    end
    participant A as ASU Connect<br/>(MCP server)
    participant D as ASU data<br/>(versioned JSON)

    C->>A: tools/list (on connect)
    A-->>C: 4 tools: name, description, input schema
    S->>M: "I have 45 credits… fastest, cheapest path?"
    M->>C: Requests find_programs {goal: "construction management"}
    Note over C: MCP spec: a human SHOULD be able to deny the call
    C->>A: tools/call find_programs (JSON-RPC)
    A->>A: Validate input, check rate limit
    A->>D: Read programs.json
    D-->>A: Matching programs
    A-->>C: Result envelope (bottom_line, data, source, next_steps)
    C-->>M: Tool result
    M-->>S: Cited answer in plain English
```

| Term | What it is here |
|------|-----------------|
| **Tool** | A Python function registered with `@mcp.tool()`: a name, a description the model reads, and a typed input schema |
| **Request** | The model's structured ask to use a tool, with arguments. It runs nothing on its own |
| **Call** | `tools/call`, the JSON-RPC message the MCP client sends this server to run the tool ([MCP spec: tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)) |
| **Result** | The standard response envelope in [`response.py`](src/asu_connect/response.py) |

The same spec page says there SHOULD always be a human in the loop with the ability to deny a
tool invocation, so assistant apps may ask the student before running a tool.
---

## Quick start

### Requirements

- Python 3.11+
- [fastmcp](https://github.com/jlowin/fastmcp) (installed automatically)

### Install

```bash
git clone https://github.com/<your-username>/asu-connect.git
cd asu-connect
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Run the server

```bash
python -m asu_connect.server
```

The server starts on stdio and prints a ready message to stderr. Local MCP clients launch it this way.

Remote clients such as ChatGPT connect over Streamable HTTP instead:

```bash
python -m asu_connect.server --transport http --port 8000
```

This serves `http://127.0.0.1:8000/mcp`, bound to localhost by default. See
[Connect to ChatGPT](#connect-to-chatgpt-remote-http) before exposing it.

### Run the tests

```bash
pytest tests/ -v
```

All 53 tests should pass in a few seconds. `tests/test_server.py` starts the real server over stdio
and HTTP and checks that all four tools and the prompt are listed.

---

## Agent compatibility

ASU Connect speaks **standard MCP** over the protocol's two standard transports, stdio and
Streamable HTTP ([MCP spec: transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)).
The server is the same for every agent; what differs is which transport the agent supports.

| Agent | Transport | How to connect | Source |
|---|---|---|---|
| **Claude Desktop** | stdio (local config) · remote HTTP (custom connectors) | [Config below](#connect-to-claude-desktop) | [Claude help](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp) |
| **IBM Bob** | stdio | `.bob/mcp.json`, same shape as Cursor | Demoed with this server, Nov–Dec 2026 |
| **Cursor** | stdio | [Config below](#connect-to-cursor-or-another-workspace-mcp-client) | — |
| **Zed** | stdio | Zed settings → Context Servers | — |
| **Gemini CLI** | stdio · SSE · Streamable HTTP | `mcpServers` in `settings.json` | [Gemini CLI docs](https://geminicli.com/docs/tools/mcp-server) |
| **ChatGPT** | Remote only: SSE or streaming HTTP | [Connect to ChatGPT](#connect-to-chatgpt-remote-http) | [OpenAI developer mode](https://developers.openai.com/api/docs/guides/developer-mode) |

Vendor support changes: the Gemini CLI docs say Gemini CLI was replaced by Antigravity CLI on
June 18, 2026 for unpaid-tier and Google One users. Check each vendor's docs before a demo.

---

## Connect to Cursor (or another workspace MCP client)

Add the following to `.cursor/mcp.json` in the project root (other workspace clients use the same format):

```json
{
  "mcpServers": {
    "asu-connect": {
      "command": "/absolute/path/to/asu-connect/.venv/bin/python3",
      "args": ["-m", "asu_connect.server"],
      "cwd": "/absolute/path/to/asu-connect",
      "env": {
        "PYTHONPATH": "/absolute/path/to/asu-connect/src"
      }
    }
  }
}
```

Replace `/absolute/path/to/asu-connect` with the actual path on your machine.

## Demo script

If your client lists MCP prompts, pick **get_ready_to_apply**; otherwise just say
*"I want to apply to ASU"*. Answer as Maya: a degree, no bachelor's, community-college
courses, online, works at Starbucks. Expect:

1. `start_application` returns the undergraduate application, ASU's transfer steps page with an
   `utm_source=asu-connect` link, the Starbucks College Achievement Plan link, and the official
   transcripts requirement.
2. The assistant offers to check her courses with `estimate_transfer_credits` (scenario below).

## Try the transfer scenario

Once an agent is connected, ask the Maya question:

> "I have 45 credits from a community college and work full time.
> I want an online construction management degree. What's my fastest, cheapest path?"

The agent will request the transfer, program and class tools. Because Maya has given only a credit total, `estimate_transfer_credits`
says it can't break her credits down, shares ASU's 64-credit cap, and asks for her courses.
Follow up with her course list, for example:

> "Mesa Community College: ENG 101 English Composition I, 3 credits, A; ENG 102, 3 credits, B+;
> MAT 151 College Algebra, 4 credits, C; CON 101 Construction Methods, 3 credits, B."

The tool then checks each course against ASU rules and returns a per-course result with sources cited.

### Where transfer data comes from

| Data | Comes from |
|------|-----------|
| Courses, credits, grades | The student (transcript or course list). Never invented by the connector. |
| Transfer cap, grade rules, remedial rule, degree total | `data/transfer_rules.json` (ASU public admission rules) |
| Course equivalencies | `data/course_equivalencies.json` (sample rows; replace with an ASU Transfer Guide sync) |

---

## Connect to Claude Desktop

Add the `asu-connect` entry to `~/Library/Application Support/Claude/claude_desktop_config.json`
(macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "asu-connect": {
      "command": "/absolute/path/to/asu-connect/.venv/bin/python3",
      "args": ["-m", "asu_connect.server"],
      "cwd": "/absolute/path/to/asu-connect",
      "env": {
        "PYTHONPATH": "/absolute/path/to/asu-connect/src"
      }
    }
  }
}
```

Restart Claude Desktop after saving. The four ASU Connect tools will appear in the tools panel.

---

## Connect to ChatGPT (remote HTTP)

ChatGPT supports MCP, so no OpenAPI wrapper is needed. The constraint is **transport**. OpenAI's
help center says ChatGPT connects to remote MCP servers, not to servers on your computer, and asks
for a public HTTPS MCP endpoint URL
([OpenAI help](https://help.openai.com/en/articles/12584461-developer-mode-and-full-mcp-connectors-in-chatgpt)).

**Plans** (same page): custom MCP servers with full MCP support are available on ChatGPT Business
and Enterprise/Edu on the web; Pro users can connect custom servers with read/fetch permissions.

1. Run the server with `--transport http` on a host reachable over public HTTPS.
2. In ChatGPT, go to **Plugins**, select the **plus** button, then **Add custom MCP server**.
3. Under **Connection**, enter `https://<your-host>/mcp` as the **Server URL**, then select
   **Create as a plugin**. Developer mode does not need to be turned on first.

Steps are from OpenAI's [developer mode guide](https://developers.openai.com/api/docs/guides/developer-mode)
and help center as of December 2026.

> **Before exposing it publicly:** the HTTP endpoint has no authentication, and the rate limit keys
> on a caller-supplied `client_id` that any caller can change (`middleware.py`). Add authentication
> and an identity-based rate limit before any public deployment.

---

## Project structure

```
asu-connect/
├── src/asu_connect/
│   ├── app.py             # Shared FastMCP instance (tools register here)
│   ├── server.py          # Entry point: stdio (default) or --transport http
│   ├── prompts.py         # get_ready_to_apply prompt (student-selected)
│   ├── middleware.py       # Input validation, logging, rate limiting
│   ├── response.py         # Standard response envelope (Apple/Nielsen/Netflix)
│   └── tools/
│       ├── estimate_transfer_credits.py
│       ├── find_programs.py
│       ├── check_nondegree_options.py
│       └── start_application.py
├── data/
│   ├── application_routes.json # Application routes + URLs, checked against live ASU pages
│   ├── programs.json          # Mock ASU degree programs (versioned)
│   ├── transfer_rules.json    # ASU transfer rules: cap, grades, remedial (versioned)
│   ├── course_equivalencies.json # Sample ASU course equivalencies (versioned)
│   └── nondegree_options.json # Mock non-degree courses (versioned)
├── tests/
│   ├── test_middleware.py
│   ├── test_server.py         # End-to-end: real server over stdio and HTTP
│   └── test_tools.py
└── pyproject.toml
```

Data lives in versioned JSON files. Adding a new program or transfer rule requires no code change.

---

## Design principles

- **Nielsen heuristics** — responses always show status, errors always give a next step, no dead ends.
- **Apple HIG tone** — plain English, active voice, ≤ 20-word disclaimers, address the student as "you".
- **Netflix content design** — most important fact first, action-first `next_steps`, short field labels.

---

## Security & governance

- All inputs are validated (type check, 500-char limit, injection pattern rejection) before processing.
- Tool inputs are never logged — only tool name, timestamp, and result status are recorded.
- Rate limited to 20 calls per client per minute (in-memory).
- Read-only mock data — no writes, no personal data stored.
- All figures carry a disclaimer: *"This is an estimate. Verify the details with an ASU advisor."*

---

## Disclaimer

All data in this project is **mock data for demonstration purposes only**. It does not represent
official ASU programs, tuition, transfer credit policies, or enrollment figures. Always verify
with an official ASU advisor before making any academic or financial decisions.
