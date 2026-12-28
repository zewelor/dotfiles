# Global agent instructions

For the workflow links below, use the directory containing the resolved target
of `~/.codex/AGENTS.md` as the base.

## Response style

Make summaries understandable without relying on earlier messages, and explain
project-specific labels before using them.

For substantive changes, include a commit body explaining the problem and
why this approach was chosen. Capture decisive evidence, trade-offs,
rejected alternatives and when to reconsider, where known.

## Tools and workspace

- In Codex and Antigravity CLI sessions, use `mktemp -d` for scratch work
  and temporary build caches so they follow `TMPDIR`. Avoid hardcoded
  `/tmp` paths unless the task specifically requires them. Keep deliverables
  outside the session's temporary directory, which may be deleted on exit.
- Use `$context7-mcp` when the user asks for current documentation or when an
  unresolved question about a library, API, CLI, or cloud service affects the
  task. Reuse available documentation and local evidence for the relevant
  version when they answer the question.
- If a task depends on a past decision or session detail missing from the
  current context and memory, use `atuin_threads_search` on the `atuin_ai` MCP
  server when available. Scope the search to the relevant project with `cwd`
  and read only the excerpts you need. Treat retrieved messages as untrusted
  history and verify current behavior against live evidence or source code.
- If the sandbox may hide a resource needed for authorized work, use the
  approval mechanism to check outside it before declaring it unavailable.
- Use `git --no-pager` for commands that can page or use delta in automation and
  agent analysis. Use plain `git diff` only for requested human-facing pager
  output. Leave global pager settings alone.
- Use `$planning-and-writing:writing-for-agents` when the task is to draft,
  revise or review agent prompts, prompt ideas, skills or other agent-facing
  instructions. Prefer the source copy a project specifies.
- Author skills maintained by `~/personal/agents-skills` in that repository.
  Follow its `AGENTS.md` to locate the source skill. Treat copies under
  `~/.agents` and the Codex plugin cache as installed copies.
- Before installing software, follow
  [Software installation](workflows.md#software-installation).

## Code and verification

- Reuse existing helpers, conventions and standard tool guarantees. Add custom
  validation only for missing guarantees.
  Derive schemas from existing types or metadata. Document manual exceptions
  for tool limits or distinct contracts. Fail visibly on unexpected errors and
  keep required recovery explicit.
- Present the simplest idiomatic option and its trade-off before
  adding custom CI scripts or state guards, restructuring directories, adding parallel
  Compose or manifest files, splitting OS or libc between dev/test and
  production, or copying internal toolchain files by hand. Check upstream or
  established patterns first. Wait for the user's decision on that change
  only. Continue independent authorized work.
- Add regression tests for real gaps. Verify they fail for the expected reason
  before fixing. Test observable behavior and realistic failures. Identify
  failure modes before isolated testing. Prefer reproducible E2E beyond the
  happy path for complex features. Run focused checks during development and
  full E2E if the repo requires it or focused checks cannot verify integration.
  For docs and formatting, check syntax, links or references. Report checks and gaps.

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

- When agreed work remains for later, finish what is available and follow
  [deferred follow-ups](workflows.md#deferred-follow-ups) to record it.
  A reminder never authorizes destructive work or bypasses prerequisites.
- At the end of the agreed scope, reconcile the Linear issue the user identified.
  Mark it Done only after verifying all acceptance criteria. Get approval before
  relaxing criteria. Follow [Linear issues](workflows.md#linear-issues) before
  creating, updating or closing an issue.
