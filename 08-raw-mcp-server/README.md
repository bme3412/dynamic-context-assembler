# 08 · Raw MCP Server & Client

> A JSON-RPC Model Context Protocol server exposing a local Postgres DB with scoped permissions, written without an SDK.

**Shows:** you understand tooling at the protocol level, not just the wrapper level.

## What it does

```
client ◄── JSON-RPC 2.0 over stdio ──► server ──► Postgres (read-only role)
```

Both sides are hand-written against the MCP specification: message framing, the initialize handshake, capability negotiation, and tool calls. No MCP SDK on either side.

## Design sketch

- **Transport:** stdio, newline-delimited JSON-RPC 2.0 messages. Logs go to stderr only; stdout is the protocol channel.
- **Lifecycle:** `initialize` → `notifications/initialized` → normal operation.
- **Tools:** `list_tables`, `describe_table`, `query` (read-only SQL).
- **Scoped permissions, enforced in two layers:**
  1. A dedicated Postgres role with `SELECT` on an allowlisted schema only, plus a statement timeout and row limit. This is the real boundary.
  2. Server-side checks (single statement, read-only transaction) as defence in depth.
- **Errors:** protocol errors as JSON-RPC error objects; tool failures as tool results with `isError`.

Write against the current spec revision at <https://modelcontextprotocol.io/specification> and record the protocol version you targeted here.

## Milestones

- [ ] JSON-RPC 2.0 layer: requests, responses, notifications, error codes
- [ ] stdio transport
- [ ] `initialize` handshake and capability negotiation
- [ ] `tools/list` and `tools/call`
- [ ] Postgres read-only role and seed data in the `mcp_demo` schema
- [ ] The three tools
- [ ] Raw client that spawns the server and drives a session
- [ ] Permission tests: writes, DDL, other schemas and multi-statement input are all refused
- [ ] Interop check: connect the server to a real MCP host (Claude Code or the MCP Inspector)

## Done when

A real MCP host can use the server, and the permission tests show the database role refuses writes even if the server-side checks are bypassed.

## Setup

```bash
docker compose -f ../docker-compose.yml up -d
uv sync --extra dev
```
