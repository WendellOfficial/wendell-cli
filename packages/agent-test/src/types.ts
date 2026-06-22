export interface WendellTool {
  name: string;
  description?: string;
  arguments?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface WendellAgentInput {
  schema_version: string;
  task: string;
  scenario?: Record<string, unknown>;
  transcript?: unknown[];
  available_tools?: WendellTool[];
  case?: Record<string, unknown>;
  instruction?: string;
  [key: string]: unknown;
}

export interface WendellToolCall {
  name: string;
  args?: Record<string, unknown>;
  result?: unknown;
  [key: string]: unknown;
}

export interface WendellAgentOutput {
  message: string;
  tool_calls: WendellToolCall[];
  metrics?: Record<string, unknown>;
  [key: string]: unknown;
}

export type WendellAdapterHandler = (
  input: WendellAgentInput,
) => WendellAgentOutput | Promise<WendellAgentOutput>;
