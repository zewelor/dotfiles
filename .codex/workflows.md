# Workflow notes

## Deferred follow-ups

- Use the destination the user requests. Otherwise, track agreed project work
  in Linear. Update the existing issue or create one. Record the conditions
  for starting and closing it. Set a due date only for a real deadline.
  Follow [Linear issues](#linear-issues) before writing.
- Use Google Tasks for personal tasks and reminders tied to an agreed date or
  scheduled event. If the project work is in Linear, add a linked Google Task
  only when a separate reminder is needed.
- Reuse an existing Google Task when available. For a reminder, use the agreed
  or schedule-derived date. Ask for the date only when needed to schedule it.
- Give the task a clear title. In the notes, record the current state, affected
  resources or repository, next steps, completion and cleanup prerequisites,
  canonical links, and the verified session ID and full resume command when
  available.
- Follow `$gog` for auth, dry-run and writes. Read back the saved title, date,
  notes and status. Report the task link or the failure.

## Linear issues

- Default to team `MCA` when creating issues unless the user or project
  instructions specify another team.
- Only when the user explicitly invokes `$brain-dump` to capture an idea,
  follow the skill instead of the usual routing and classification rules.
  Skip related-issue and label lookups. Accept an unambiguous creation
  response without a separate readback. Verify uncertain outcomes without
  repeating the write.
- Re-read the identified issue at the end of the agreed scope. Verify all
  acceptance criteria, including required delivery and runtime checks. Keep
  the issue open with an accurate status and the missing evidence or decision
  when criteria are unmet.
- Use `In Progress` only for active work, `Todo` for selected work ready to
  start, `Backlog` for agreed work deferred until capacity allows, and
  `Ideas` for uncommitted proposals.
- Use `Blocked` when work must wait for a dependency, decision or observation
  period. Record what lets work resume. Recheck that condition during status
  reviews, even after the review date passes.
- Mark verified work `Done`. Track optional improvements separately when
  agreed. Keep collection issues open indefinitely only by explicit request.
- Reconcile the description, checklist and status with concise edits to
  existing information. Skip writes when current. Keep work history out of the
  description. Comment on explicit request or optionally with a short closing
  summary. Limit reconciliation to the issue identified by the user.
- When creating or updating an issue, inspect team and workspace labels and
  related issues. Apply the exact existing project or area label and use all
  relevant area labels for cross-area work. Ask which label to use or whether
  to create one if the area or label is unclear or missing. Create new labels
  only with the user's approval.
- Add an existing type label such as `Bug`, `Improvement` or `Feature` when it
  fits. Leave it unset when none fits and ask when ambiguous. Assign a Linear
  project when requested or when an existing project clearly covers the work. Keep the
  project label when assigning the project field. Leave the field unset if
  assigning it would require creating a project solely for categorization.
- When discovering Linear tools, list names first and read only the schemas
  for the operations you need.
- Read back the intended fields and status after a write. If the response is
  an error or ambiguous, reread the issue before retrying or reporting failure.
  Treat matching fields as saved. If the readback is unavailable, report the
  pending update as unverified. Report confirmed write failures with the
  pending update.

## Software installation

Keep project dependencies local and one-off tools temporary.
Manage server installations through Ansible inventory.

For one-off tools managed by mise, prefer `mise install-into <tool>@<version> <dir>`.
Create a private work directory with `mktemp -d` and pass a fresh
subdirectory as `<dir>` because mise can delete and recreate the destination.
Locate the installed executable and run it by its full path.
Set any required `PATH` entries or runtime variables for that invocation
only. Verify the executable and version before relying on the result.

Never redirect `MISE_INSTALLS_DIR` for a temporary install while using the
user's global shim directory. Mise can rebuild those shims from the
temporary tool set and make unrelated commands unavailable.

For persistent installs on a machine whose `~/.zshrc.d/profile.zsh` sets
`DOTFILES_PROFILE=desktop`, follow the defaults below.

- Check existing installations and prefer channels maintained by
  `update-all`. Explain exceptions and how updates will work.
- Check the upstream project's installation instructions and available
  packages before choosing an installation method.
- Prefer prebuilt CLIs via `mise-local <tool>`. Outside interactive Zsh or
  with `MISE_CONFIG_DIR` set, use
  `mise use --path "$HOME/.config/mise/config.local.toml" <tool>`.
  Leave shared dotfiles-managed configuration unchanged unless requested.
  Verify the active executable and version.
- For GUI apps, prefer official APT repositories, then Flatpak, then AppImage.
  Integrate AppImages with Gear Lever and verify their update manager.
