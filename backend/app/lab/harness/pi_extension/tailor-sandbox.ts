// TailorAI H3 sandbox extension for pi.
// shortcut: only `bash` is registered, no file tools (the model uses `cat`, heredocs, `sed` in the container).
import { type ChildProcess, spawn } from "node:child_process";

const MAX_OUTPUT_CHARS = 50_000;
const MAX_CAPTURE_BYTES = MAX_OUTPUT_CHARS * 4 + 4_096;
const MAX_VALIDATION_ATTEMPTS = 3;

let validationAttempts = 0;

interface ToolResult {
  content: Array<{ type: "text"; text: string }>;
  details: { exitCode: number; truncated: boolean };
}

interface PiLike {
  registerTool: (tool: {
    name: string;
    label: string;
    description: string;
    promptSnippet?: string;
    parameters: Record<string, unknown>;
    execute: (
      toolCallId: string,
      params: { command: string },
      signal?: AbortSignal,
      onUpdate?: unknown,
      ctx?: unknown,
    ) => Promise<ToolResult>;
  }) => void;
  on: (eventName: string, handler: (event: any, ctx?: any) => any) => void;
}

function parseSandboxArgv(raw: string | undefined): string[] {
  if (!raw) {
    throw new Error("tailor-sandbox: TAILOR_SANDBOX_ARGV is required");
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch (err) {
    throw new Error(
      `tailor-sandbox: TAILOR_SANDBOX_ARGV must be valid JSON (${err instanceof Error ? err.message : String(err)})`,
    );
  }
  if (
    !Array.isArray(parsed) ||
    parsed.length < 2 ||
    !parsed.every((item): item is string => typeof item === "string" && item.length > 0) ||
    parsed[0].trim().length === 0
  ) {
    throw new Error(
      "tailor-sandbox: TAILOR_SANDBOX_ARGV must be a JSON array of at least 2 non-empty strings",
    );
  }
  return parsed;
}

const KILL_GRACE_MS = 3_000;

function killQuietly(child: ChildProcess, signal: NodeJS.Signals): void {
  try {
    child.kill(signal);
  } catch {
    // Ignore if the child already exited.
  }
}

// shortcut: on Windows the shim gets no SIGTERM, so its container is only stopped by the
// sandbox sweep after the deadline; upgrade when the shim has a stop channel besides signals.
function killProcessTree(child: ChildProcess): void {
  if (process.platform === "win32" && child.pid !== undefined) {
    const killer = spawn("taskkill", ["/PID", String(child.pid), "/T", "/F"], {
      shell: false,
      windowsHide: true,
      stdio: "ignore",
    });
    killer.on("error", () => killQuietly(child, "SIGKILL"));
    killer.on("exit", (code) => {
      if (code !== 0) killQuietly(child, "SIGKILL");
    });
    return;
  }
  // SIGTERM first: the shim stops its container on it; SIGKILL if it does not leave.
  killQuietly(child, "SIGTERM");
  setTimeout(() => killQuietly(child, "SIGKILL"), KILL_GRACE_MS).unref();
}

function runInSandbox(
  argv: readonly string[],
  command: string,
  signal?: AbortSignal,
): Promise<{ text: string; exitCode: number; truncated: boolean }> {
  if (signal?.aborted) {
    return Promise.resolve({
      text: "[aborted]\n[exit -1]",
      exitCode: -1,
      truncated: false,
    });
  }

  return new Promise((resolve) => {
    const [exe, ...prefix] = argv;
    const child = spawn(exe, [...prefix, "--", "bash", "-c", command], {
      shell: false,
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
    });

    const chunks: Buffer[] = [];
    let capturedBytes = 0;
    let overflowed = false;
    let settled = false;

    const collect = (chunk: Buffer): void => {
      if (capturedBytes < MAX_CAPTURE_BYTES) {
        const remaining = MAX_CAPTURE_BYTES - capturedBytes;
        if (chunk.length <= remaining) {
          chunks.push(chunk);
          capturedBytes += chunk.length;
        } else {
          chunks.push(chunk.subarray(0, remaining));
          capturedBytes += remaining;
          overflowed = true;
        }
      } else {
        overflowed = true;
      }
    };

    child.stdout?.on("data", collect);
    child.stderr?.on("data", collect);

    const onAbort = (): void => {
      killProcessTree(child);
    };
    signal?.addEventListener("abort", onAbort, { once: true });

    const finish = (code: number | null, errMessage?: string): void => {
      if (settled) return;
      settled = true;
      signal?.removeEventListener("abort", onAbort);

      let output = Buffer.concat(chunks).toString("utf8");
      if (errMessage) {
        output = output ? `${output}\n${errMessage}` : errMessage;
      }

      const truncated = overflowed || output.length > MAX_OUTPUT_CHARS;
      if (truncated) {
        output = `${output.slice(0, MAX_OUTPUT_CHARS)}\n[output truncated at ${MAX_OUTPUT_CHARS} characters]`;
      }

      const exitCode = code ?? -1;
      resolve({
        text: `${output}\n[exit ${exitCode}]`,
        exitCode,
        truncated,
      });
    };

    // Fixed text: the system error message carries host paths.
    child.on("error", () => finish(-1, "runner: the sandbox could not start"));
    child.on("close", (code) => finish(code));
  });
}

export default function tailorSandbox(pi: PiLike): void {
  const argv = parseSandboxArgv(process.env.TAILOR_SANDBOX_ARGV);
  const validateCommand = process.env.TAILOR_VALIDATE_COMMAND?.trim() || "";

  pi.registerTool({
    name: "bash",
    label: "bash",
    description: "Run a bash command inside the TailorAI sandbox container.",
    promptSnippet: "Run a bash command inside the sandbox container",
    parameters: {
      type: "object",
      properties: {
        command: {
          type: "string",
          description: "The bash command to run inside the sandbox container.",
        },
      },
      required: ["command"],
      additionalProperties: false,
    },
    async execute(_toolCallId, params, signal) {
      if (typeof params?.command !== "string") {
        throw new Error("tailor-sandbox: bash tool requires a string command");
      }
      const { text, exitCode, truncated } = await runInSandbox(argv, params.command, signal);
      return {
        content: [{ type: "text", text }],
        details: { exitCode, truncated },
      };
    },
  });

  // Model-written `.pi/` files in the work folder must never become host code.
  pi.on("project_trust", () => ({ trusted: "no" }));

  // `!` and `!!` would run on the host through pi's local bash: send them to the shim.
  pi.on("user_bash", async (event: { command: string }) => {
    const { text, exitCode, truncated } = await runInSandbox(argv, event.command);
    return { result: { output: text, exitCode, cancelled: false, truncated } };
  });

  pi.on("session_start", () => {
    validationAttempts = 0;
  });

  pi.on("tool_call", (event: { toolName?: string }) => {
    if (event?.toolName !== "bash") {
      return {
        block: true,
        reason: `Tool "${event?.toolName ?? "unknown"}" is blocked by tailor-sandbox; use bash inside the sandbox container.`,
      };
    }
    return undefined;
  });

  if (validateCommand) {
    pi.on("agent_before_settle", async (event: { entries?: unknown[] }, ctx?: { signal?: AbortSignal }) => {
      if (validationAttempts >= MAX_VALIDATION_ATTEMPTS) {
        return undefined;
      }
      const { text, exitCode } = await runInSandbox(argv, validateCommand, ctx?.signal);
      if (exitCode === 0) {
        return undefined;
      }
      validationAttempts += 1;
      const priorEntries = Array.isArray(event?.entries) ? event.entries : [];
      return {
        entries: [
          ...priorEntries,
          {
            type: "custom_message",
            customType: "tailor-validation",
            content: `Validation failed (attempt ${validationAttempts}/${MAX_VALIDATION_ATTEMPTS}):\n${text}`,
            display: false,
          },
        ],
        continue: true,
      };
    });
  }
}
