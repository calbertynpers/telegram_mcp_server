# Bugfix Requirements Document

## Introduction

TMS-003 shipped a `make venv` target and README troubleshooting section to work around the macOS `UF_HIDDEN` / Python 3.14 `.pth` interaction. However, the workaround is purely preventive — it only helps if the developer remembers to run `make venv` after every `uv` operation. Any raw `uv sync`, `uv pip install`, or `uv venv` invocation silently re-applies `UF_HIDDEN` and breaks the next MCP server cold start. There is no detection, no warning, and no self-healing: the user discovers the breakage only when Claude Desktop logs show `No module named telegram_mcp_server`.

This spec introduces a self-healing launcher script (`scripts/launch-mcp.sh`) that runs `chflags -R nohidden .venv` on every boot before exec-ing the venv Python interpreter. MCP client configurations (README snippets, CLAUDE.md) are updated to point at the launcher instead of `.venv/bin/python` directly, so every cold start self-heals regardless of what happened to the venv between sessions.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN the MCP server is cold-started via `.venv/bin/python -m telegram_mcp_server` on macOS after any `uv` operation has re-applied `UF_HIDDEN` to `.venv/` contents THEN the system fails with `No module named telegram_mcp_server` because the editable-install `.pth` file is skipped by Python 3.14's `site.py`

1.2 WHEN `UF_HIDDEN` is re-applied to `.venv/` by a `uv sync`, `uv pip install`, or `uv venv` invocation THEN the system provides no detection or warning at cold-start time, and the user only discovers the breakage from MCP client error logs

1.3 WHEN the README documents MCP client configuration (Claude Desktop, Claude Code, `claude mcp add`) THEN the system instructs users to point the `command` at `.venv/bin/python` directly, which has no self-healing capability and is vulnerable to the `UF_HIDDEN` re-application

1.4 WHEN CLAUDE.md is consulted for MCP client command guidance THEN the system provides no reference to a launcher script, leaving agent sessions and users without a self-healing invocation path

### Expected Behavior (Correct)

2.1 WHEN the MCP server is cold-started via `scripts/launch-mcp.sh` on macOS after any `uv` operation has re-applied `UF_HIDDEN` to `.venv/` contents THEN the system SHALL run `chflags -R nohidden .venv` before launching the interpreter, self-healing the venv so the `.pth` file is no longer hidden and the package is importable

2.2 WHEN the launcher script runs on any platform (including Linux and Windows/WSL) THEN the system SHALL silently skip the `chflags` step without error (via `2>/dev/null || true`) and proceed to exec the venv Python interpreter normally

2.3 WHEN the launcher script executes the venv Python interpreter THEN the system SHALL use `exec` (not fork) so the Python process replaces the shell process, keeping MCP stdio transport connected and avoiding zombie shell processes

2.4 WHEN the launcher script is invoked with additional arguments THEN the system SHALL pass all arguments through to the Python interpreter via `"$@"` for future debug flags or configuration

2.5 WHEN the launcher script resolves paths to `.venv/` and the Python interpreter THEN the system SHALL use `$(dirname "$0")`-based relative resolution, not hardcoded absolute paths, so the script works from any invocation location

2.6 WHEN the README documents MCP client configuration (Claude Desktop, Claude Code, `claude mcp add`) THEN the system SHALL instruct users to point the `command` at `scripts/launch-mcp.sh` instead of `.venv/bin/python`, providing self-healing on every cold start

2.7 WHEN CLAUDE.md is consulted for MCP client command guidance THEN the system SHALL contain a reference to `scripts/launch-mcp.sh` as the recommended MCP client command

2.8 WHEN the README Troubleshooting section is consulted THEN the system SHALL mention the launcher script as the recommended self-healing path alongside the existing manual `chflags` fallback

### Unchanged Behavior (Regression Prevention)

3.1 WHEN `make venv` (from TMS-003) is run THEN the system SHALL CONTINUE TO execute `uv sync` followed by `chflags -R nohidden .venv` as before — the launcher does not replace or modify the Makefile target

3.2 WHEN the README Troubleshooting section is consulted THEN the system SHALL CONTINUE TO contain the existing manual `chflags -R nohidden .venv` instructions as a fallback for developers who prefer the manual approach

3.3 WHEN the MCP server is launched (via any method, after the hidden flag is stripped) THEN the system SHALL CONTINUE TO start successfully, register all five tools (send_message, send_alert, get_updates, edit_message, send_photo), and communicate over stdio

3.4 WHEN environment variables `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are provided by the MCP client configuration THEN the system SHALL CONTINUE TO receive them via the client's `env` block — the launcher script SHALL NOT inject, modify, or require these variables itself

3.5 WHEN the project is used on Linux or Windows THEN the system SHALL CONTINUE TO work with existing setup methods — the launcher script is additive and its `chflags` step is a silent no-op on non-macOS platforms

---

## Bug Condition (Formal)

### Bug Condition Function

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type MCPColdStartContext
  OUTPUT: boolean

  // The bug triggers when the MCP server is cold-started on macOS
  // after UF_HIDDEN has been re-applied to .venv/ contents,
  // and the launch command has no self-healing step
  RETURN X.platform = "macOS"
     AND X.python_version >= 3.14
     AND X.venv_has_uf_hidden = true
     AND X.launch_command_has_chflags_preheal = false
END FUNCTION
```

### Fix Checking Property

```pascal
// Property: Fix Checking — Launcher self-heals UF_HIDDEN on every cold start
FOR ALL X WHERE isBugCondition(X) DO
  result ← launch_mcp_sh(X)
  ASSERT result.chflags_executed_before_python = true
     AND result.pth_file_hidden = false
     AND result.python_process_replaces_shell = true   // exec, not fork
     AND result.package_importable = true
     AND no_crash(result)
END FOR
```

### Preservation Property

```pascal
// Property: Preservation Checking — Existing workflows and non-macOS platforms unaffected
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT F(X) = F'(X)
  // make venv still works, manual chflags still documented,
  // MCP server runtime behavior unchanged, env vars untouched
END FOR
```
