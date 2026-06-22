import { stderr, stdin, stdout } from "node:process";

import type {
  WendellAdapterHandler,
  WendellAgentInput,
  WendellAgentOutput,
  WendellToolCall,
} from "./types.js";

export async function runAdapter(handler: WendellAdapterHandler): Promise<void> {
  try {
    const input = parseInput(await readStdin());
    const output = validateAgentOutput(await handler(input));
    stdout.write(`${JSON.stringify(output)}\n`);
  } catch (error) {
    stderr.write(`Wendell adapter failed: ${errorMessage(error)}\n`);
    process.exitCode = 1;
  }
}

export function validateAgentOutput(value: unknown): WendellAgentOutput {
  if (!isRecord(value)) {
    throw new Error("adapter output must be an object");
  }
  if (typeof value.message !== "string") {
    throw new Error("adapter output must include string field `message`");
  }
  const toolCalls = value.tool_calls ?? [];
  if (!Array.isArray(toolCalls)) {
    throw new Error("adapter output field `tool_calls` must be an array");
  }
  return {
    ...value,
    message: value.message,
    tool_calls: toolCalls.map(validateToolCall),
    metrics: isRecord(value.metrics) ? value.metrics : {},
  };
}

async function readStdin(): Promise<string> {
  const chunks: Buffer[] = [];
  for await (const chunk of stdin) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
  }
  return Buffer.concat(chunks).toString("utf8");
}

function parseInput(text: string): WendellAgentInput {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text || "{}");
  } catch (error) {
    throw new Error(`stdin must be Wendell JSON: ${errorMessage(error)}`);
  }
  if (!isRecord(parsed)) {
    throw new Error("stdin must be a JSON object");
  }
  return parsed as WendellAgentInput;
}

function validateToolCall(value: unknown, index: number): WendellToolCall {
  if (!isRecord(value) || typeof value.name !== "string" || !value.name) {
    throw new Error(`tool_calls[${index}] must include string field \`name\``);
  }
  if (value.args !== undefined && !isRecord(value.args)) {
    throw new Error(`tool_calls[${index}].args must be an object when present`);
  }
  return {
    ...value,
    name: value.name,
    args: isRecord(value.args) ? value.args : {},
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
