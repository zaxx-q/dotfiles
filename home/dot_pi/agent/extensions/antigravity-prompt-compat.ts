import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const TARGET_PROVIDER = "cliproxyapi";
const PI_IDENTITY =
	"You are a coding assistant running inside pi, a coding agent harness.";
const COMPATIBLE_SYSTEM_PROMPT = "You are a helpful assistant.";

export default function antigravityPromptCompat(pi: ExtensionAPI) {
	pi.on("before_agent_start", (event, ctx) => {
		if (
			ctx.model?.provider !== TARGET_PROVIDER ||
			!event.systemPrompt.includes(PI_IDENTITY)
		) {
			return undefined;
		}

		return {
			systemPrompt: event.systemPrompt.replace(
				PI_IDENTITY,
				COMPATIBLE_SYSTEM_PROMPT,
			),
		};
	});
}
