import { spawn } from "node:child_process";
import type {
	ExtensionAPI,
	ExtensionContext,
} from "@earendil-works/pi-coding-agent";
import type { TUI } from "@earendil-works/pi-tui";

export function runFullscreenProcess(
	command: string,
	args: string[],
	tui: TUI,
	cwd: string,
): Promise<void> {
	return new Promise((resolve, reject) => {
		tui.stop();
		process.stdout.write("\x1b[2J\x1b[H");

		let settled = false;
		const finish = (err?: Error) => {
			if (settled) return;
			settled = true;
			tui.start();
			tui.requestRender(true);
			if (err) reject(err);
			else resolve();
		};

		const child = spawn(command, args, {
			cwd,
			stdio: "inherit",
			env: process.env,
		});

		child.on("close", () => finish());
		child.on("error", (err) => finish(err));
	});
}

async function openLazygit(ctx: ExtensionContext): Promise<void> {
	if (!ctx.hasUI) {
		ctx.ui.notify("lazygit requires TUI mode", "error");
		return;
	}

	await ctx.ui.custom<null>((tui, _theme, _kb, done) => {
		runFullscreenProcess("lazygit", [], tui, ctx.cwd)
			.then(() => done(null))
			.catch((err: unknown) => {
				const message = err instanceof Error ? err.message : String(err);
				ctx.ui.notify(`Failed to start lazygit: ${message}`, "error");
				done(null);
			});

		return { render: () => [], invalidate: () => {} };
	});
}

export default function (pi: ExtensionAPI) {
	pi.registerCommand("lazygit", {
		description: "Open lazygit in popup terminal",
		handler: async (_args, ctx) => {
			await openLazygit(ctx);
		},
	});

	pi.registerShortcut("ctrl+shift+g", {
		description: "Open lazygit",
		handler: async (ctx) => {
			await openLazygit(ctx);
		},
	});
}
