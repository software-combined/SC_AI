// The shared picture of the world. The connector writes events; every reader applies
// them with the same function, so the connector, the server and each device always agree.

export type AgentKind = 'codex' | 'claude';
export type AgentStatus = 'idle' | 'working' | 'waiting' | 'stopped' | 'failed';
export type ScreenName = 'talk' | 'code' | 'terminal' | 'tests' | 'plan' | 'canvas';

export interface AgentProfile {
  id: string;
  name: string;
  kind: AgentKind;
  role: string;
  color: string;
  seat: number;
  /** 0 to 1. Picks a distinct built-in voice when no ElevenLabs voice is set. */
  pitch: number;
  voiceId?: string;
  project: string;
  owner: string;
}

export interface NeedOption {
  id: string;
  label: string;
  /** An SVG picture of the option, drawn by the agent. */
  picture?: string;
}

/** Something only a person can settle. */
export interface Need {
  id: string;
  kind: 'approval' | 'question';
  title: string;
  detail: string;
  options: NeedOption[];
  /** Always-asks actions need a second confirmation and a recent fingerprint or face check. */
  critical: boolean;
  category?: string;
  at: number;
}

export interface Message { id: string; from: 'you' | 'agent'; text: string; at: number }
export interface PlanStep { text: string; status: 'todo' | 'doing' | 'done' }
export interface FileChange { path: string; kind: 'added' | 'edited' | 'deleted'; diff: string; at: number }
export interface TerminalRun { id: string; command: string; output: string; exitCode: number | null; at: number }
export interface TestRun { passed: number; failed: number; running: boolean; command: string }
export interface Canvas { title: string; format: 'svg' | 'html' | 'image' | 'text'; content: string; at: number }

export interface AgentState extends AgentProfile {
  status: AgentStatus;
  headline: string;
  screen: ScreenName;
  needs: Need[];
  messages: Message[];
  plan: PlanStep[];
  changes: FileChange[];
  terminal: TerminalRun | null;
  tests: TestRun | null;
  canvas: Canvas | null;
  /** The latest short line for the agent to say aloud. */
  say: { id: string; text: string } | null;
  updatedAt: number;
}

export type WorldEventBody =
  | { type: 'agent'; profile: AgentProfile }
  | { type: 'status'; status: AgentStatus; headline: string }
  | { type: 'message'; message: Message }
  | { type: 'plan'; steps: PlanStep[] }
  | { type: 'change'; change: FileChange }
  | { type: 'terminal'; run: TerminalRun }
  | { type: 'tests'; tests: TestRun }
  | { type: 'canvas'; canvas: Canvas }
  | { type: 'need'; need: Need }
  | { type: 'need.settled'; needId: string; outcome: string; device: string }
  | { type: 'say'; id: string; text: string }
  | { type: 'stopped'; processes: number; device: string };

export type WorldEvent = WorldEventBody & { seq: number; at: number; agentId: string };

export interface WorldState {
  seq: number;
  agents: Record<string, AgentState>;
}

export const LIMITS = { messages: 60, changes: 20, output: 12_000, diff: 16_000, canvas: 1_500_000, text: 20_000 };

export const emptyState = (): WorldState => ({ seq: 0, agents: {} });

const upsert = <T>(list: T[], item: T, same: (a: T) => boolean, limit: number): T[] => {
  const index = list.findIndex(same);
  const next = index < 0 ? [...list, item] : list.map((old, i) => (i === index ? item : old));
  return next.slice(-limit);
};

function applyToAgent(agent: AgentState, event: WorldEvent): AgentState {
  const next = { ...agent, updatedAt: event.at };
  switch (event.type) {
    case 'agent':
      return { ...next, ...event.profile };
    case 'status':
      return { ...next, status: event.status, headline: event.headline };
    case 'message':
      return {
        ...next,
        messages: upsert(agent.messages, event.message, (m) => m.id === event.message.id, LIMITS.messages),
        screen: event.message.from === 'agent' && agent.screen !== 'canvas' ? 'talk' : agent.screen,
      };
    case 'plan':
      return { ...next, plan: event.steps, screen: 'plan' };
    case 'change':
      return {
        ...next,
        changes: upsert(agent.changes, event.change, (c) => c.path === event.change.path, LIMITS.changes),
        screen: 'code',
      };
    case 'terminal':
      return { ...next, terminal: event.run, screen: 'terminal' };
    case 'tests':
      return { ...next, tests: event.tests, screen: 'tests' };
    case 'canvas':
      return { ...next, canvas: event.canvas, screen: 'canvas' };
    case 'need':
      return { ...next, needs: upsert(agent.needs, event.need, (n) => n.id === event.need.id, 50) };
    case 'need.settled':
      return { ...next, needs: agent.needs.filter((need) => need.id !== event.needId) };
    case 'say':
      return { ...next, say: { id: event.id, text: event.text } };
    case 'stopped':
      return { ...next, status: 'stopped', needs: [], headline: stoppedLine(event.processes) };
  }
}

export const stoppedLine = (processes: number) =>
  processes === 0 ? 'Stopped. Nothing was running.'
    : `Stopped. ${processes} ${processes === 1 ? 'process' : 'processes'} ended.`;

/** Applies one event. Events already seen are ignored, so replays are harmless. */
export function applyEvent(state: WorldState, event: WorldEvent): WorldState {
  if (event.seq <= state.seq) return state;
  const current = state.agents[event.agentId];
  if (!current && event.type !== 'agent') return { ...state, seq: event.seq };
  const base: AgentState = current ?? {
    ...(event as Extract<WorldEvent, { type: 'agent' }>).profile,
    status: 'idle', headline: 'Ready', screen: 'talk', needs: [], messages: [], plan: [], changes: [],
    terminal: null, tests: null, canvas: null, say: null, updatedAt: event.at,
  };
  return { seq: event.seq, agents: { ...state.agents, [event.agentId]: applyToAgent(base, event) } };
}

export const isStuck = (agent: AgentState) => agent.needs.length > 0 || agent.status === 'failed';

/** Agents that need a person, longest wait first. */
export function needsYou(state: WorldState): AgentState[] {
  const since = (agent: AgentState) => agent.needs[0]?.at ?? agent.updatedAt;
  return Object.values(state.agents).filter(isStuck).sort((a, b) => since(a) - since(b));
}
