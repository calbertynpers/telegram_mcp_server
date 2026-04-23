# Bugfix Requirements Document

## Introduction

When the MCP server is launched from a working directory other than the repo root (e.g. Claude Desktop launching from `$HOME`), startup fails with `No module named telegram_mcp_server`. The root cause is a three-way interaction between `uv` setting the BSD `UF_HIDDEN` flag on `.venv/` contents, CPython 3.14's `site.py` skipping hidden `.pth` files, and editable installs relying on those `.pth` files to register a meta-path finder.

The README already documents the symptom, cause, and manual fix (`chflags -R nohidden .venv`). However, the fix is easy to forget after any `uv sync` / `uv pip install` / `uv venv` invocation because `uv` re-applies the hidden flag every time. This spec addresses the remaining gaps: a convenience Makefile target that automates the workaround, and a CLAUDE.md update so agent sessions use the correct command.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a developer runs `uv sync` or `uv pip install -e .` or `uv venv` on macOS THEN the system leaves the BSD `UF_HIDDEN` flag set on all files inside `.venv/`, causing the editable-install `.pth` file to be skipped by Python 3.14's `site.py` and making the package unimportable from any cwd other than the repo root

1.2 WHEN a developer sets up or refreshes the venv THEN there is no single convenience command that both syncs dependencies and strips the hidden flag, requiring the developer to remember a manual `chflags -R nohidden .venv` step every time

1.3 WHEN an AI agent session (Claude Code) starts THEN CLAUDE.md Section 3 (Commands) contains no reference to the venv setup command, so the agent has no guidance on how to correctly create or refresh the virtual environment

### Expected Behavior (Correct)

2.1 WHEN a developer runs the convenience venv target (e.g. `make venv`) on macOS THEN the system SHALL run `uv sync` followed by `chflags -R nohidden .venv`, producing a working venv where the editable-install `.pth` file is not hidden and the package is importable from any working directory

2.2 WHEN a developer needs to set up or refresh the venv THEN there SHALL be a single documented Makefile target (`make venv`) that performs both dependency sync and hidden-flag removal in one step

2.3 WHEN an AI agent session reads CLAUDE.md Section 3 (Commands) THEN it SHALL find a reference to the `make venv` target with a brief explanation of its purpose, so the agent uses the correct command for venv setup

### Unchanged Behavior (Regression Prevention)

3.1 WHEN the project is used on Linux or Windows (where `UF_HIDDEN` does not apply) THEN the system SHALL CONTINUE TO work with standard `uv sync` and `pip install -e .` without requiring the Makefile target

3.2 WHEN the README Troubleshooting section is consulted THEN the system SHALL CONTINUE TO contain the existing manual `chflags -R nohidden .venv` instructions for developers who prefer not to use the Makefile

3.3 WHEN the MCP server is launched with the venv interpreter from a non-repo-root cwd (after the hidden flag is stripped) THEN the system SHALL CONTINUE TO start successfully and register all five tools (send_message, send_alert, get_updates, edit_message, send_photo)

---

## Bug Condition (Formal)

### Bug Condition Function

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type VenvSetupContext
  OUTPUT: boolean

  // The bug triggers when uv is used on macOS and no chflags cleanup follows
  RETURN X.platform = "macOS"
     AND X.tool = "uv"
     AND X.python_version >= 3.14
     AND X.chflags_applied = false
END FUNCTION
```

### Fix Checking Property

```pascal
// Property: Fix Checking — make venv strips hidden flags
FOR ALL X WHERE isBugCondition(X) DO
  result ← make_venv(X)
  ASSERT result.uv_sync_succeeded = true
     AND result.chflags_applied = true
     AND result.pth_file_hidden = false
     AND result.package_importable_from_any_cwd = true
END FOR
```

### Preservation Property

```pascal
// Property: Preservation Checking — non-macOS and existing workflows unaffected
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT existing_setup(X) = existing_setup'(X)
END FOR
```
