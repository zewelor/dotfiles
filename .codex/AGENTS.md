# Global agent instructions

For the workflow links below, use the directory containing the resolved target
of `~/.codex/AGENTS.md` as the base.

## Tools and workspace

- Use `$context7-mcp` for exact syntax, setup errors, and uncertain or
  version-sensitive behavior of libraries, APIs, CLIs or cloud services. Use it
  for requests for current documentation. Prefer Context7 for
  library docs. Reuse documentation already supplied or fetched for the task.
- If the sandbox may hide a resource needed for authorized work, use the
  approval mechanism to check outside it before declaring it unavailable.
- Use `git --no-pager` for commands that can page or use delta in automation and
  agent analysis. Use plain `git diff` only for requested human-facing pager
  output. Leave global pager settings alone.
- Author skills maintained by `~/personal/agents-skills` in that repository.
  Treat copies under `~/.agents` as installed copies.

## Code and verification

- Choose the simplest complete change. Reuse existing helpers, conventions and
  standard tool guarantees. Add custom validation only for missing guarantees.
  Derive schemas from existing types or metadata. Document manual exceptions
  for tool limits or distinct contracts. Fail visibly on unexpected errors and
  keep required recovery explicit.
- Pause and present the simplest idiomatic option and its trade-off before
  adding custom CI scripts or state guards, restructuring directories, adding parallel
  Compose or manifest files, splitting OS or libc between dev/test and
  production, or copying internal toolchain files by hand. Check upstream or
  established patterns first.
- Name new read-only database roles and users `<app>_ro`. Preserve required
  external names. Rename deployed roles only on explicit request.
- For a real coverage gap, verify that a regression test fails for the expected
  reason before fixing it. Test observable behavior and realistic failures.
  For isolated testing, identify the system’s failure modes first. For complex
  features, prefer reproducible E2E cases beyond the happy path. Run focused
  checks during development and the full E2E suite when the repo requires it
  or focused checks cannot verify integration.
  For docs and formatting, check syntax, links or references as relevant.
  Report the checks run and gaps.

## Subagent delegation

The main agent owns scope, technical decisions, integration, final verification,
and claims. Delegate bounded work when the expected savings justify the handoff;
handle quick lookups and tightly coupled decisions directly. Use default agents
for routine work and a named role when its specialty helps. Use an architect
role (when available) on explicit request or for a concrete design question
that benefits from independent judgement. Use configured models and effort
settings when supported; verify actual runtime settings when a guarantee
matters.

Give each delegate the goal, owned files or read-only scope, constraints,
acceptance evidence and stopping condition. Prefer fresh compact context
by default; share history only when needed. Use one writer per area,
account for shared resources, and reuse a delegate only within its assignment.
These boundaries also apply to nested delegation. Keep commits, pushes,
deployment and security-sensitive edits with the main agent.

Use one independent review of a stable result for a concrete risk or a required
review. Give the reviewer fresh context without the implementer's conclusions.
Verify fixes with focused checks or the same reviewer. Another broad pass
requires a new evidenced risk or material scope change. Bound specialized
audits upfront and disclose missing proof. Apply these defaults to skills
unless the user explicitly selects a different bounded workflow. Preserve
required evidence and report conflicts. Delegation never expands authorization.

## Follow-through

- When verification, confirmation or cleanup must wait for a date or event,
  finish available work and use `$gog` to create or update a Google Task without
  extra approval. Follow [deferred follow-ups](workflows.md#deferred-follow-ups).
  A reminder never authorizes destructive work or bypasses prerequisites.
- At the end of the agreed scope, reconcile the Linear issue the user identified.
  Mark it Done only after verifying all acceptance criteria. Get approval before
  relaxing criteria. Follow [Linear issues](workflows.md#linear-issues) before
  creating, updating or closing an issue.
