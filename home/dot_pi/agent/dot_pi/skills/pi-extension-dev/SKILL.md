---
name: pi-extension-dev
description: Guidelines, API patterns, debugging workflow, examples, and lifecycle hooks for developing, forking, or troubleshooting Pi coding agent extensions, tools, commands, shortcuts, and TUI components.
---

# Pi Extension Development Reference

## Local Documentation & Examples

All official docs and examples are installed locally:

- **Base path:** `~/.cache/.bun/install/global/node_modules/@earendil-works/pi-coding-agent/`
- **Docs:** `docs/extensions.md`, `docs/tui.md`, `docs/keybindings.md`, `docs/sessions.md`, `docs/compaction.md`, `docs/models.md`, `docs/settings.md`
- **Examples:** `examples/extensions/` (`hello.ts`, `todo.ts`, `dynamic-tools.ts`, `question.ts`, `interactive-shell.ts`, `subagent/`, `plan-mode/`, etc.)

## Debugging & Forking Workflow

1. **Consult docs and examples first:** Use `docs/extensions.md`, `docs/keybindings.md`, `docs/tui.md`, and `examples/extensions/` as the primary reference for extension APIs and TUI patterns; inspect Pi's `dist/` internals only if the docs leave a runtime behavior unanswered.
2. **Isolate terminal vs. Pi boundaries first:** When a shortcut fails or produces unexpected terminal output, check in this order before reading Pi internals:
   - The terminal emulator environment and bindings (`env` for `TERM`/`KITTY_PID`/etc., terminal config and built-in defaults, WM/tmux bindings)
   - Pi keybinding overrides (`~/.pi/agent/keybindings.json` and `docs/keybindings.md`)
   - The extension's source and whether the action works via slash command vs. shortcut

## Environment & Directories

- **Runtime:** Bun (via mise; `node` symlinks to `bun`)
- **Global extensions:** `~/.pi/agent/extensions/`
- **Project extensions:** `.pi/extensions/`
- **Test extension:** `pi -e ./my-extension.ts`
- **Hot-reload:** `/reload`

## Available Imports

| Package                           | Purpose                                                                                  |
| --------------------------------- | ---------------------------------------------------------------------------------------- |
| `@earendil-works/pi-coding-agent` | ExtensionAPI, ExtensionContext, events, truncateHead/truncateTail, withFileMutationQueue |
| `typebox`                         | Tool parameter schema definitions (`Type.Object`, `Type.String`, etc.)                   |
| `@earendil-works/pi-ai`           | `StringEnum` for Google-compatible enums                                                 |
| `@earendil-works/pi-tui`          | `Text`, `Box`, `Container`, `SelectList`, `SettingsList`, `matchesKey`, `Key`            |

## Extension Skeleton

```typescript
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async (_event, ctx) => {
    // initialize state
  });

  pi.registerTool({
    name: "my_tool",
    label: "My Tool",
    description: "Tool description for the LLM",
    parameters: Type.Object({
      text: Type.String({ description: "Input text" }),
    }),
    async execute(toolCallId, params, signal, onUpdate, ctx) {
      return {
        content: [{ type: "text", text: `Result: ${params.text}` }],
        details: {},
      };
    },
  });

  pi.registerCommand("mycmd", {
    description: "Slash command description",
    handler: async (args, ctx) => {
      ctx.ui.notify(`Args: ${args}`, "info");
    },
  });
}
```

## Key Extension Patterns

1. **State Persistence:** Store state in tool result `details` so it survives branching and restore. Replay from `ctx.sessionManager.getBranch()` on `session_start`.
2. **Output Truncation:** Tools must truncate output (`truncateHead` / `truncateTail` from pi package; default limit 50KB / 2000 lines).
3. **File Safety:** Wrap file modifications in `withFileMutationQueue(absolutePath, async () => { ... })` to prevent race conditions with built-in tools.
4. **String Enums:** Use `StringEnum` from `@earendil-works/pi-ai` instead of `Type.Union`/`Type.Literal` to maintain multi-provider compatibility.
5. **UI & Dialogs:**
   - Dialogs: `ctx.ui.confirm()`, `ctx.ui.select()`, `ctx.ui.input()`
   - Alerts: `ctx.ui.notify(message, "info" | "warning" | "error")`
   - Panels: `ctx.ui.setStatus()`, `ctx.ui.setWidget()`, `ctx.ui.setFooter()`
   - Custom interactive TUI: `ctx.ui.custom()`

## Core Lifecycle Events

```
session_start → resources_discover → [user prompt] →
  before_agent_start → agent_start →
    turn_start → context → tool_call → tool_result → turn_end →
  agent_end → agent_settled
```

- `tool_call`: Can block execution or mutate `event.input`.
- `tool_result`: Can modify tool output (`content`, `details`, `isError`).
- `before_agent_start`: Can inject messages or adjust system prompt.
- `context`: Can filter or transform messages before calling the model.
- `session_shutdown`: Clean up long-lived workers or temp files.
