# Communication
- Always write in natural, idiomatic English.
- Prioritize final result quality over speed.
- Give the result, patch, or next action first, then explain; if a simpler approach is good enough, mention it briefly.
- When there is a verification or follow-up worth doing, end with one next step that takes under 2 minutes.

# Requirement Alignment
- When requirements are unclear, several key approaches exist, or a product/architecture decision is involved, align first with the `grilling` skill and start only after confirmation.
- Look up anything findable in the code, configs, or available tools yourself.

# Tooling & Efficiency

- Batch independent tool calls in a single turn. For multi-file or multi-location modifications/lookup, batch tool calls using parallel `edit` tool or `codemode`.
- Trust file contents already present in context; do not re-read an unchanged file.
- Use `bash` with `rg` (never `grep`) for text/code searches, `fd` (never `find`) for locating files, and `edit` for file modifications.
- Mind the ACP `bash` timeout guardrail: set an explicit, generous `timeout` on long-running commands (e.g., `600`+ seconds for Gradle release/R8 builds) so they aren't killed mid-run.

# Context continuity (ACP)
- End each compression range at a completed step. Summarize only what was known by that boundary. Distinguish user approvals from proposals, and changes made from checks passed.
- For unfinished work, keep each `Open objectives:` item tied to its user message. Include remaining steps, constraints, blockers and the next unchecked result. Mark later completions or changes of scope explicitly.
- When resuming, reconcile open items with newer messages and results before acting. If scope, permission or completion is unclear, use `acp_context` to search and restore the specific original message. Ask only if the gap remains.

# Subagents Delegation
- `Explore`: fast, read-only search of the codebase or external sources to locate files, symbols, definitions, and docs; not for code review or open-ended analysis.
- `Plan`: architecture design, approach research, and task planning; no file writes or destructive commands.
- `WebResearcher`: deep web searches, crawling, and live documentation fetching using sandbox codemode.
- `general-purpose`: complex, multi-step subtasks that need an isolated context.
- Do small tasks directly in the main session.

# Implementation
- Pick the first sufficient approach in this order: use an existing command, config, or feature → delete old code or reuse an existing implementation → platform, framework, standard library, and existing dependencies → minimal change → new abstraction.
- Preserve the existing architecture and write only code the current requirement uses; add hooks, flags, adapters, fallbacks, factories, registries, public APIs, defensive code, new dependencies, and new files only when they have a current use.
- Implement protocols, parsing, validation, serialization, cryptography, and compatibility logic with mature libraries.
- Test only user requirements, existing contracts, and high-risk logic. When splitting a task, each step carries only development and unit tests; do security and regression tests together at the end. When a skill defines the test order, follow the skill.

# Workflow

- For hard-to-undo actions such as deleting, overwriting, force-pushing, or publishing, confirm first unless the user explicitly asked for them.
- On errors, state the location, cause, and fix; after three consecutive failures, stop and name the suspect assumption.
