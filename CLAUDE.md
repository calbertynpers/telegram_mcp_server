# Project: telegram mcp server

> **Implementation agent instructions.** This file is auto-loaded by Claude Code on every session. Specs are authored in Kiro and live under `.kiro/specs/`. Your job is to implement against those specs, not to redesign them.

---

## 1. Source of truth

- **Specs live in `.kiro/specs/`.** Each feature has its own subfolder containing `requirements.md`, `design.md`, and `tasks.md` (Kiro's standard EARS-format spec structure).
- **The spec is authoritative.** If the spec conflicts with something in code, the spec wins unless the user explicitly says otherwise.
- **Never silently deviate from the spec.** If you believe the spec is wrong, incomplete, or ambiguous, stop and surface the issue before writing code. Propose an edit to the spec first; don't work around it.
- **Kiro hooks and steering rules** in `.kiro/steering/` and `.kiro/hooks/` are also authoritative — read them before making architectural decisions.

### Before starting any task

1. Read the relevant spec folder in full (`requirements.md` → `design.md` → `tasks.md`).
2. Check `.kiro/steering/` for project-wide rules.
3. Check the existing codebase for patterns already established — match them.
4. Only then start implementing.

---

## 2. Tech stack

<!-- Fill in per project. Delete sections that don't apply. -->

- **Language / runtime:Python 3.14**

---

## 3. Commands

Run these from the repo root. Prefer these over improvising.

- `make venv` — set up or refresh the virtual environment on macOS with editable install. Runs `uv sync` and then strips the `UF_HIDDEN` flag from `.venv/`. Use this for development (code changes take effect without reinstalling).
- `make install` — set up the virtual environment with a **non-editable** install. Runs `uv sync`, then `pip install .` to copy the package into `site-packages/` as a wheel. **Use this before launching via any MCP client** (Claude Desktop, Claude Code, Kiro) — it eliminates the `.pth` / `UF_HIDDEN` failure mode entirely. After editing source code, re-run `make install` to pick up changes.
- `scripts/launch-mcp.sh` — legacy launcher script (TMS-004). Blocked by macOS Sequoia's `com.apple.provenance` attribute on files created by IDEs/agents. **Prefer `make install` + direct `.venv/bin/python` invocation instead.**

---

## 4. Repository layout

```
.
├── .kiro/
│   ├── specs/              # Feature specs (authoritative)
│   ├── steering/           # Project-wide rules Kiro & Claude both follow
│   └── hooks/              # Kiro automation hooks
├── src/                    # Application code
├── infra/                  # CDK / Terraform
├── tests/                  # Test suites mirroring src/
└── CLAUDE.md               # This file
```

<!-- Expand with real top-level folders and a one-line purpose for each. -->

---

## 5. Coding conventions

- **Match existing patterns first.** Grep for similar code before inventing a new shape.
- **Small, composable modules.** If a file passes ~300 lines, consider splitting.
- **No new dependencies without asking.** Justify why the stdlib / existing deps can't do it.
- **Typed everything.** No `any` in TS, no untyped dicts in Python where a dataclass/TypedDict fits.
- **Error handling:** [project-specific — e.g. "throw typed errors, catch at route handlers, never swallow"]
- **Logging:** [e.g. "structured JSON via pino, no console.log in committed code"]
- **Naming:** [e.g. "kebab-case filenames, PascalCase types, camelCase functions"]

### AWS-specific

- **Least privilege IAM.** Every new Lambda gets its own scoped role; no wildcards unless justified in the spec.
- **Environment via Parameter Store or Secrets Manager**, never hardcoded, never in `.env` committed to git.
- **CDK constructs over raw CloudFormation.** Reuse the constructs already in `infra/constructs/`.
- **Resource naming:** `${project}-${env}-${resource}` (e.g. `myapp-dev-orders-queue`).

---

## 6. Testing policy

- **Every new function with non-trivial logic gets a test.** No exceptions for "it's simple."
- **Tests live beside or mirror the source** (`src/foo.ts` → `tests/foo.test.ts` or `src/foo.test.ts`).
- **Run the full test suite before declaring a task done.** Not just the tests you touched.
- **Integration tests for anything crossing a service boundary** (Lambda → DynamoDB, API → queue, etc.).
- **Never commit with failing or skipped tests.** If you need to skip, explain why in the commit and open a TODO.

---

## 7. Workflow: how to implement a Kiro task

1. **Read the full spec folder** for the feature (`requirements.md`, `design.md`, `tasks.md`).
2. **Pick the next unchecked task** from `tasks.md` unless the user specifies otherwise.
3. **State the plan back briefly** — what files you'll touch, what tests you'll add. Wait for confirmation if the change is large or touches infra/IAM/data model.
4. **Implement in small commits.** One logical change per commit, conventional commit style (`feat:`, `fix:`, `chore:`, `test:`, `refactor:`).
5. **Write/update tests in the same commit as the code.**
6. **Run lint, typecheck, and tests** before handing back.
7. **Update `tasks.md`** — tick off completed items. Don't invent new tasks; if scope grew, flag it.
8. **Summarise what changed** and what's left, referencing the spec sections.

### When not to proceed

Stop and ask if:
- The spec is ambiguous or contradicts existing code.
- The task requires new AWS resources or IAM changes not described in the spec.
- The task requires a new external dependency.
- The task touches auth, billing, secrets, or production data.
- Tests would need to be deleted or skipped to make the change work.

---

## 8. Things to never do

- Never commit secrets, API keys, or AWS credentials. Even in tests.
- Never run destructive AWS commands (`cdk destroy`, `aws s3 rb`, `DROP TABLE`) without explicit confirmation in the same message.
- Never disable tests, typecheck, or lint rules to make a task pass.
- Never edit files under `.kiro/specs/` without being explicitly asked — that's Kiro's territory.
- Never push directly to `main` / `master`. Branch naming: `feat/<spec-name>`, `fix/<issue>`.
- Never use `git push --force` on shared branches.
