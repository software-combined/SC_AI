import type { AgentProfile, WorldEventBody } from '../../shared/state.ts';
import { PRODUCT, TOOLS } from '../names.ts';
import type { Flag } from '../policy.ts';

/** What the connector gives each agent program. */
export interface Host {
  profile: AgentProfile;
  /** The project folder. */
  cwd: string;
  /** Marks every program this run starts. */
  runId: string;
  tools: { url: string; token: string };
  /** Overrides for the agent program, used by the tests. */
  command?: string[];
  env?: Record<string, string>;
  model?: string;
  session: string | null;
  saveSession(id: string): void;
  emit(body: WorldEventBody): void;
  /** Resolves when a person approves or declines. */
  approve(flag: Flag, detail: string): Promise<boolean>;
  finished(text: string): void;
  failed(reason: string): void;
}

export interface Runner {
  send(text: string): Promise<void>;
  /** The program's process, for the stop control. */
  readonly pid: number | undefined;
  close(): void;
}

export const STEERING = `You are a colleague in ${PRODUCT}, a 3D workplace. The person mostly checks in from a phone and listens to you.

- Work visually. Before you explain a design, a comparison, a flow or a result, call the ${TOOLS} "show" tool with a clear SVG picture. Use large text (at least 28 px in a 1200 by 750 view), few words and strong contrast.
- When you need a decision, call the ${TOOLS} "ask" tool with two to four options, then end your turn. The answer arrives as the next message. Give each option a small SVG picture when a picture helps. Never leave a question only in text.
- Keep a short plan with your plan or task tool for work with more than two steps.
- End every turn with one or two short spoken sentences: the result first, then what happens next. No headings, lists or code in that message.
- You have full access to this computer. A few actions pause for the person's approval. If one is declined, do not try another way to do it.`;

const basename = (file: string) => file.split(/[\\/]/).filter(Boolean).at(-1) ?? file;
export const line = (text: string, limit = 90) => {
  const single = text.replace(/\s+/g, ' ').trim();
  return single.length > limit ? `${single.slice(0, limit - 1)}…` : single;
};
/** The last line a program wrote before it ended, without colours, times and log levels. */
export const lastError = (output: string) => line(output.replace(/\x1b\[[\d;]*m/g, '').trim().split('\n').at(-1)!
  .replace(/^\s*\d{4}-\d\d-\d\dT\S+\s+/, '').replace(/^\s*(?:error|warn|fatal)\b:?\s*/i, ''), 160);
export const headlines = {
  command: (command: string) => `Running ${line(command, 60)}`,
  edit: (file: string) => `Editing ${basename(file)}`,
  read: (file: string) => `Reading ${basename(file)}`,
};
/** Codex reports the shell it used. People only need the command. */
export const plainCommand = (command: string) => {
  const match = /^(?:\S*\/)?(?:ba|z|da)?sh\s+-l?c\s+(['"]?)([\s\S]*)\1$/.exec(command.trim())
    ?? /^(?:"[^"]*[\\/](?:pwsh|powershell)\.exe"|\S*\b(?:pwsh|powershell)(?:\.exe)?)\s+(?:-NoProfile\s+)?-Command\s+(['"]?)([\s\S]*)\1$/i.exec(command.trim());
  return match ? match[2]!.replaceAll(`'\\''`, "'") : command;
};
