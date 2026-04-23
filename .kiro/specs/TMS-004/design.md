# Self-Healing Launcher Script — Bugfix Design

## Overview

TMS-003 introduced `make venv` to combine `uv sync` with `chflags -R nohidden .venv`, but the workaround is purely preventive — it only helps if the developer remembers to run it after every `uv` operation. Any raw `uv sync` silently re-applies `UF_HIDDEN` and breaks the next MCP server cold start. The user discovers the breakage only when Claude Desktop logs `No module named telegram_mcp_server`.

This fix introduces a self-healing launcher script (`scripts/launch-mcp.sh`) that runs `chflags -R nohidden .venv` on every boot before `exec`-ing the venv Python interpreter. MCP client configurations in README and CLAUDE.md are updated to point at the launcher instead of `.venv/bin/python` directly, so every cold start self-heals regardless of what happened to the venv between sessions.

## Glossary

- **Bug_Condition (C)**: The condition that triggers the bug — an MCP cold start on macOS where `UF_HIDDEN` has been re-applied to `.venv/` after a `uv` operation, and the launch command has no self-healing `chflags` step
- **Property (P)**: The desired behavior — the launcher strips `UF_HIDDEN` before exec-ing Python, so the `.pth` file is visible and the package is importable from any cwd
- **Preservation**: Existing `make venv` target (TMS-003), manual `chflags` troubleshooting docs, MCP server runtime behavior, env var injection via client config — all unchanged
- **`launch-mcp.sh`**: The POSIX sh launcher script at `scripts/launch-mcp.sh` that self-heals the venv and execs the Python interpreter
- **`exec`**: Shell builtin that replaces the current process with the given command (no fork), critical for MCP stdio transport
- **`UF_HIDDEN`**: BSD file flag set by `uv` on macOS; causes Python 3.14's `site.py` to skip `.pth` files
- **MCP stdio transport**: The communication channel between MCP client and server over stdin/stdout; requires the Python process to be the direct child (not behind a forked shell)

## Bug Details

### Bug Condition

The bug manifests when the MCP server is cold-started via `.venv/bin/python -m telegram_mcp_server` on macOS after any `uv` operation has re-applied `UF_HIDDEN` to `.venv/` contents. The launch command has no self-healing capability — it invokes the Python interpreter directly without first stripping the hidden flag, so the editable-install `.pth` file is skipped by Python 3.14's `site.py`.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type MCPColdStartContext
  OUTPUT: boolean

  RETURN input.platform = "macOS"
         AND input.python_version >= 3.14
         AND input.venv_has_uf_hidden = true
         AND input.launch_command_has_chflags_preheal = false
END FUNCTION
```

### Examples

- **Example 1**: Developer runs `uv sync` to add a dependency, then restarts Claude Desktop. The config points at `.venv/bin/python`. Cold start fails with `No module named telegram_mcp_server`. **Expected**: Launcher runs `chflags -R nohidden .venv` before exec-ing Python; server starts normally.
- **Example 2**: CI or agent session runs `uv pip install -e .` which re-applies `UF_HIDDEN`. Next MCP client connection fails silently. **Expected**: Launcher self-heals on next cold start.
- **Example 3**: Developer on Linux uses the launcher script. `chflags` is not available. **Expected**: The `chflags` step fails silently (`2>/dev/null || true`), Python is exec-ed normally, server starts.
- **Edge case**: Launcher is invoked from `$HOME` (as Claude Desktop does). **Expected**: `$(dirname "$0")`-based path resolution finds `.venv/bin/python` relative to the script location, not the caller's cwd.

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- `make venv` (TMS-003) continues to run `uv sync && chflags -R nohidden .venv` — the launcher does not replace or modify the Makefile target
- README Troubleshooting section retains the existing manual `chflags -R nohidden .venv` instructions as a fallback
- MCP server runtime behavior is unchanged — all five tools (send_message, send_alert, get_updates, edit_message, send_photo) register and communicate over stdio as before
- Environment variables (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) continue to be provided by the MCP client's `env` block — the launcher does not inject, modify, or require these variables
- Linux and Windows developers are unaffected; the launcher's `chflags` step is a silent no-op

**Scope:**
All inputs that do NOT involve a macOS MCP cold start with `UF_HIDDEN` re-applied are completely unaffected by this fix. This includes:
- Running the MCP server after `make venv` has already stripped the flag
- Using `pip install -e .` directly (non-uv workflow)
- Any platform other than macOS
- The `make venv` Makefile target itself
- MCP server runtime behavior (tool registration, message handling, error responses)

## Hypothesized Root Cause

Based on the bug description, the root cause is a gap in the defense-in-depth strategy:

1. **No self-healing at launch time**: The MCP client config points directly at `.venv/bin/python`, which has no mechanism to detect or fix `UF_HIDDEN` before the interpreter starts. The `make venv` workaround is preventive only — it requires the developer to remember to run it.

2. **`uv` silently re-applies `UF_HIDDEN`**: Every `uv sync`, `uv pip install`, or `uv venv` invocation re-sets the hidden flag on `.venv/` contents. This is by design in `uv` and cannot be prevented without an upstream fix.

3. **README snippets point at raw Python**: All MCP client configuration examples in the README use `.venv/bin/python` as the command, providing no interception point for self-healing.

4. **No launcher script exists**: The project lacks a wrapper script that could run `chflags` before exec-ing Python. This is the gap this fix addresses.

## Correctness Properties

Property 1: Bug Condition - Launcher self-heals UF_HIDDEN on every cold start

_For any_ MCP cold start where the bug condition holds (macOS, Python ≥ 3.14, `UF_HIDDEN` re-applied, launch via `scripts/launch-mcp.sh`), the launcher SHALL execute `chflags -R nohidden .venv` before exec-ing the venv Python interpreter, ensuring the `.pth` file is visible and the package is importable.

**Validates: Requirements 2.1, 2.3, 2.5**

Property 2: Preservation - Non-macOS and existing workflows unchanged

_For any_ input where the bug condition does NOT hold (non-macOS platform, or `UF_HIDDEN` not present, or launch via other methods), the launcher SHALL silently skip the `chflags` step and exec Python normally, and all existing workflows (`make venv`, manual `chflags`, MCP server runtime) SHALL produce the same results as before the fix.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

## Fix Implementation

### Changes Required

**File**: `scripts/launch-mcp.sh` (new file)

**Specific Changes**:
1. **Create launcher script**: POSIX sh script (`#!/bin/sh`) at `scripts/launch-mcp.sh`
2. **Path resolution**: Use `SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)` then `REPO_DIR` as parent of `SCRIPT_DIR` to resolve `.venv/bin/python` relative to the script, not the caller's cwd
3. **Self-healing chflags**: Run `chflags -R nohidden "$REPO_DIR/.venv" 2>/dev/null || true` — silent no-op on non-macOS
4. **Exec Python**: Use `exec "$REPO_DIR/.venv/bin/python" -m telegram_mcp_server "$@"` — replaces the shell process (no fork), passes through all arguments
5. **No env var injection**: The script does not set, modify, or require `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID`
6. **No `uv sync`**: Dependency management stays in `make venv` (TMS-003)
7. **Make executable**: `chmod +x scripts/launch-mcp.sh`

**File**: `README.md`

**Specific Changes**:
8. **Claude Desktop snippet**: Change `command` from `.venv/bin/python` to `scripts/launch-mcp.sh`, remove `args` array (launcher handles `-m telegram_mcp_server` internally)
9. **Claude Code `.mcp.json` snippet**: Same change as Claude Desktop
10. **Claude Code `claude mcp add` snippet**: Update the command to use `scripts/launch-mcp.sh`
11. **Troubleshooting section**: Add a note recommending the launcher as the self-healing path, keeping the manual `chflags` as fallback

**File**: `CLAUDE.md`

**Specific Changes**:
12. **Add launcher reference**: Add a note in Section 3 (Commands) or a new entry mentioning `scripts/launch-mcp.sh` as the recommended MCP client command

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, verify the bug condition exists (README snippets point at raw Python, no launcher script), then verify the fix introduces the correct script and documentation without breaking existing content.

Since this fix involves a new shell script and documentation updates, testing combines static content verification with shell script analysis.

### Exploratory Bug Condition Checking

**Goal**: Confirm the bug condition exists — no launcher script, README snippets point at `.venv/bin/python`, CLAUDE.md has no launcher reference.

**Test Plan**: Check the repository state before the fix is applied.

**Test Cases**:
1. **No launcher script exists**: Verify `scripts/launch-mcp.sh` does not exist (confirms gap)
2. **README points at raw Python**: Verify README MCP client snippets use `.venv/bin/python` as command (confirms vulnerability)
3. **CLAUDE.md missing launcher reference**: Verify CLAUDE.md does not mention `launch-mcp.sh` (confirms gap)

**Expected Counterexamples**:
- `scripts/launch-mcp.sh` does not exist → no self-healing at launch time
- README snippets use `.venv/bin/python` → every cold start is vulnerable to `UF_HIDDEN`

### Fix Checking

**Goal**: Verify that after the fix, the launcher script exists with correct content and documentation is updated.

**Pseudocode:**
```
FOR ALL repo_state WHERE isBugCondition(repo_state) DO
  result := apply_fix(repo_state)
  ASSERT result.launcher_exists = true
     AND result.launcher_is_posix_sh = true
     AND result.launcher_has_chflags_with_silent_fail = true
     AND result.launcher_uses_exec = true
     AND result.launcher_uses_dirname_resolution = true
     AND result.launcher_passes_args_via_dollar_at = true
     AND result.launcher_does_not_inject_env_vars = true
     AND result.launcher_does_not_run_uv_sync = true
     AND result.readme_snippets_point_at_launcher = true
     AND result.claude_md_references_launcher = true
     AND result.readme_troubleshooting_mentions_launcher = true
END FOR
```

### Preservation Checking

**Goal**: Verify that existing documentation and workflows are unchanged.

**Pseudocode:**
```
FOR ALL repo_state WHERE NOT isBugCondition(repo_state) DO
  ASSERT makefile_venv_target_unchanged(repo_state)
     AND readme_troubleshooting_manual_chflags_preserved(repo_state)
     AND claude_md_existing_content_preserved(repo_state)
     AND mcp_server_runtime_unchanged(repo_state)
     AND no_env_var_injection(repo_state)
END FOR
```

**Testing Approach**: Example-based testing is appropriate because the fix involves a new shell script with deterministic content and documentation updates with known before/after states. The input domain is small and well-defined.

**Test Cases**:
1. **Makefile Preservation**: Verify `Makefile` `venv` target still contains `uv sync && chflags -R nohidden .venv` after fix
2. **README Troubleshooting Preservation**: Verify manual `chflags -R nohidden .venv` instructions are still present
3. **CLAUDE.md Preservation**: Verify existing Section 3 `make venv` entry and all other sections are unchanged
4. **No env var injection**: Verify `scripts/launch-mcp.sh` does not contain `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID`

### Unit Tests

- Verify `scripts/launch-mcp.sh` starts with `#!/bin/sh` (POSIX sh, no bashisms)
- Verify script contains `chflags -R nohidden` with `2>/dev/null || true`
- Verify script uses `exec` to launch Python (not a subshell or fork)
- Verify script uses `$(dirname "$0")`-based path resolution
- Verify script passes `"$@"` to the Python command
- Verify script does not contain `uv sync` or `uv pip`
- Verify script does not reference `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID`

### Property-Based Tests

Property-based testing is not well-suited for this fix because the changes are a static shell script and documentation updates with a fixed, small input domain. Example-based tests and shell script linting provide sufficient coverage.

### Integration Tests

- Verify `scripts/launch-mcp.sh` is syntactically valid POSIX sh (via `sh -n scripts/launch-mcp.sh`)
- Verify the script is executable (`test -x scripts/launch-mcp.sh`)
- Verify README MCP client snippets reference `scripts/launch-mcp.sh` as the command
- Verify CLAUDE.md references `scripts/launch-mcp.sh`
- Optional: On macOS, run the launcher and verify it execs Python successfully
