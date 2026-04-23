# macOS Hidden Flag Workaround — Tasks

## Task 1: Create Makefile with `venv` target
- [x] 1.1 Create a new `Makefile` at the repo root
- [x] 1.2 Add a `.PHONY: venv` declaration
- [x] 1.3 Add a `venv` target with recipe: `uv sync && chflags -R nohidden .venv`
- [x] 1.4 Verify the Makefile is syntactically valid by running `make --dry-run venv` (or `make -n venv`)

## Task 2: Update CLAUDE.md Section 3 (Commands)
- [x] 2.1 Add a `make venv` entry under Section 3 (Commands) with a brief explanation: sets up / refreshes the virtual environment on macOS by running `uv sync` and stripping the `UF_HIDDEN` flag
- [x] 2.2 Verify all existing CLAUDE.md content (Sections 1, 2, 4–8) is unchanged

## Task 3: Verify preservation of existing documentation
- [x] 3.1 Verify README.md Troubleshooting section still contains the manual `chflags -R nohidden .venv` instructions
- [x] 3.2 Verify no unintended files were modified (only Makefile is new, only CLAUDE.md is edited)
