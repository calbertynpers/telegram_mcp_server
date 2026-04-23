# macOS Hidden Flag Workaround — Bugfix Design

## Overview

On macOS, `uv` sets the BSD `UF_HIDDEN` flag on all files inside `.venv/`. Python 3.14's `site.py` skips hidden `.pth` files, which breaks editable installs when the interpreter is launched from a working directory other than the repo root (e.g. Claude Desktop launching from `$HOME`). The README already documents the manual workaround (`chflags -R nohidden .venv`), but developers must remember to re-run it after every `uv sync` / `uv pip install` / `uv venv`.

This fix introduces a Makefile with a `venv` target that runs `uv sync && chflags -R nohidden .venv` in one step, and updates CLAUDE.md Section 3 so agent sessions use the correct command. The change is purely additive — no existing files are modified beyond appending a command reference to CLAUDE.md.

## Glossary

- **Bug_Condition (C)**: The condition that triggers the bug — a macOS venv setup via `uv` where `chflags -R nohidden .venv` has not been run afterward, causing `.pth` files to remain hidden and editable installs to break under Python 3.14
- **Property (P)**: The desired behavior — a single `make venv` command that syncs dependencies and strips the hidden flag, producing a working venv importable from any cwd
- **Preservation**: Existing workflows (manual `uv sync`, README troubleshooting docs, Linux/Windows usage) must remain unchanged
- **`UF_HIDDEN`**: BSD file flag that marks a file as hidden from Finder; set by `uv` on macOS for `.venv/` contents
- **`.pth` file**: Python path configuration file processed by `site.py` at interpreter startup; editable installs use these to register a meta-path finder
- **Editable install**: A `pip install -e .` (or `uv pip install -e .`) that installs a package by reference rather than copy, relying on a `.pth` file to hook into `sys.path`

## Bug Details

### Bug Condition

The bug manifests when a developer uses `uv` to set up or refresh a virtual environment on macOS with Python 3.14, and does not manually strip the `UF_HIDDEN` flag afterward. The editable-install `.pth` file is skipped by `site.py`, making the package unimportable from any cwd other than the repo root.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type VenvSetupAction
  OUTPUT: boolean

  RETURN input.platform = "macOS"
         AND input.tool = "uv"
         AND input.python_version >= 3.14
         AND input.action IN ["sync", "pip_install_editable", "venv"]
         AND NOT chflags_nohidden_applied_after(input)
END FUNCTION
```

### Examples

- **Example 1**: Developer runs `uv sync` on macOS with Python 3.14. The `.pth` file gets `UF_HIDDEN`. Claude Desktop (launching from `$HOME`) fails with `No module named telegram_mcp_server`. **Expected**: A single `make venv` command would have prevented this.
- **Example 2**: Developer runs `uv pip install -e .` after adding a dependency. Hidden flag is re-applied. Server breaks again on next Claude Desktop restart. **Expected**: `make venv` handles both sync and flag removal.
- **Example 3**: AI agent session starts, reads CLAUDE.md, and runs `uv sync` (no `make venv` reference exists). Venv is broken. **Expected**: CLAUDE.md Section 3 directs the agent to `make venv`.
- **Edge case**: Developer on Linux runs `uv sync`. No `UF_HIDDEN` flag exists on Linux. Everything works without `make venv`. **Expected**: Existing workflow is unaffected.

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Manual `uv sync` and `pip install -e .` workflows continue to work on all platforms (the Makefile is additive, not a replacement)
- README Troubleshooting section retains the existing manual `chflags -R nohidden .venv` instructions
- MCP server startup behavior is unchanged — the fix only affects venv setup, not runtime
- Linux and Windows developers are unaffected; they never encounter `UF_HIDDEN`

**Scope:**
All inputs that do NOT involve macOS venv setup via `uv` with Python ≥ 3.14 are completely unaffected by this fix. This includes:
- Running the MCP server (runtime behavior)
- Using `pip install -e .` directly (non-uv workflow)
- Any platform other than macOS
- Reading or following the README troubleshooting section

## Hypothesized Root Cause

Based on the bug description, the root cause is well-understood (not a code bug but a tooling interaction):

1. **`uv` sets `UF_HIDDEN` on `.venv/` contents**: This is by design in `uv` — it hides the venv from Finder. The flag is re-applied on every `uv sync`, `uv pip install`, and `uv venv` invocation.

2. **Python 3.14 `site.py` skips hidden `.pth` files**: A security hardening change in CPython 3.14 causes `site._process_pth_file` to skip any `.pth` file with the `UF_HIDDEN` flag set.

3. **No automation exists**: The project lacks a convenience command that combines `uv sync` with `chflags -R nohidden .venv`. Developers must remember the manual step.

4. **Agent sessions lack guidance**: CLAUDE.md Section 3 (Commands) has no reference to venv setup, so AI agents default to `uv sync` alone, which leaves the venv broken.

The fix does not address the upstream `uv` behavior (that requires an upstream fix). Instead, it wraps the workaround in a discoverable, repeatable Makefile target.

## Correctness Properties

Property 1: Bug Condition — Makefile venv target contains both sync and chflags commands

_For any_ Makefile produced by this fix, the `venv` target SHALL contain both `uv sync` and `chflags -R nohidden .venv` commands, ensuring that running `make venv` performs dependency sync and hidden-flag removal in a single step.

**Validates: Requirements 2.1, 2.2**

Property 2: Preservation — CLAUDE.md Section 3 references make venv without removing existing content

_For any_ modification to CLAUDE.md, the fix SHALL add a `make venv` reference to Section 3 (Commands) without removing or altering any existing content in the file, preserving all current agent instructions.

**Validates: Requirements 2.3, 3.2**

Property 3: Preservation — README troubleshooting section unchanged

_For any_ state of the repository after the fix is applied, the README.md Troubleshooting section SHALL continue to contain the manual `chflags -R nohidden .venv` instructions, preserving the existing documented workaround for developers who prefer not to use the Makefile.

**Validates: Requirements 3.2**

## Fix Implementation

### Changes Required

**File**: `Makefile` (new file)

**Specific Changes**:
1. **Create Makefile**: Add a new `Makefile` at the repo root with a `venv` target
2. **`venv` target recipe**: The target runs `uv sync` followed by `chflags -R nohidden .venv`
3. **`.PHONY` declaration**: Mark `venv` as phony since it doesn't produce a file named `venv`

**File**: `CLAUDE.md`

**Function**: Section 3 (Commands)

**Specific Changes**:
4. **Add `make venv` reference**: Append a command entry under Section 3 explaining the target and its purpose (e.g. "Set up / refresh the virtual environment on macOS: `make venv` — runs `uv sync` and strips the `UF_HIDDEN` flag so editable installs work from any cwd")

**File**: `README.md` (optional enhancement)

**Specific Changes**:
5. **Optional**: Add a note in the Troubleshooting Fix section mentioning `make venv` as the automated alternative, with a link to the upstream `uv` issue if available

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, verify the bug condition (missing automation) exists in the current state, then verify the fix introduces the correct files and content without breaking existing documentation.

Since this is a file-creation and documentation fix (not a code logic fix), testing focuses on static content verification rather than runtime behavior.

### Exploratory Bug Condition Checking

**Goal**: Confirm the bug condition exists — no Makefile with a `venv` target, and CLAUDE.md Section 3 lacks a `make venv` reference.

**Test Plan**: Check the repository state before the fix is applied.

**Test Cases**:
1. **No Makefile exists**: Verify no `Makefile` is present at the repo root (confirms gap)
2. **CLAUDE.md missing venv reference**: Verify Section 3 of CLAUDE.md does not mention `make venv` (confirms gap)
3. **README has manual workaround only**: Verify README Troubleshooting mentions `chflags` but not `make venv` (confirms manual-only state)

**Expected Counterexamples**:
- Makefile does not exist → developer has no automated workaround
- CLAUDE.md Section 3 is empty → agent sessions have no venv setup guidance

### Fix Checking

**Goal**: Verify that after the fix, the Makefile and CLAUDE.md contain the correct content.

**Pseudocode:**
```
FOR ALL repo_state WHERE isBugCondition(repo_state) DO
  result := apply_fix(repo_state)
  ASSERT result.makefile_exists = true
     AND result.makefile_has_venv_target = true
     AND result.venv_target_contains_uv_sync = true
     AND result.venv_target_contains_chflags = true
     AND result.claude_md_section3_references_make_venv = true
END FOR
```

### Preservation Checking

**Goal**: Verify that existing documentation and workflows are unchanged.

**Pseudocode:**
```
FOR ALL repo_state WHERE NOT isBugCondition(repo_state) DO
  ASSERT readme_troubleshooting_unchanged(repo_state)
     AND claude_md_other_sections_unchanged(repo_state)
     AND existing_workflows_unaffected(repo_state)
END FOR
```

**Testing Approach**: Example-based testing is appropriate here because the fix is purely additive (new file + append to existing file). The input domain is small and well-defined — we verify specific file contents rather than generating random inputs.

**Test Cases**:
1. **README Preservation**: Verify README.md Troubleshooting section still contains `chflags -R nohidden .venv` manual instructions after fix
2. **CLAUDE.md Preservation**: Verify all existing CLAUDE.md content (Sections 1, 2, 4–8) is unchanged after fix
3. **No unintended file changes**: Verify only Makefile (new) and CLAUDE.md (appended) are modified

### Unit Tests

- Verify Makefile `venv` target contains `uv sync` command
- Verify Makefile `venv` target contains `chflags -R nohidden .venv` command
- Verify Makefile declares `.PHONY: venv`
- Verify CLAUDE.md Section 3 contains `make venv` after fix

### Property-Based Tests

Property-based testing is not well-suited for this fix because the changes are static file content (a Makefile and a documentation update) with a fixed, small input domain. Example-based tests provide sufficient coverage.

### Integration Tests

- Verify `make venv` is a valid Make target (parse Makefile syntax)
- Verify CLAUDE.md remains valid Markdown after the edit
- Optional: On macOS with `uv` installed, run `make venv` and verify `.pth` files are not hidden
