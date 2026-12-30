import { randomUUID } from 'node:crypto';
import type { Ack, Command, SignedCommand } from '../shared/protocol.ts';
import { applyEvent, emptyState, LIMITS, type AgentProfile, type Canvas, type WorldEvent, type WorldEventBody, type WorldState, type Need } from '../shared/state.ts';
import { createClaude } from './agents/claude.ts';
import { createCodex } from './agents/codex.ts';
import { line, type Host, type Runner } from './agents/host.ts';
import type { Mask } from './masks.ts';
import type { Flag } from './policy.ts';
import { endProcesses } from './processes.ts';
import type { AgentConfig, Config, Store } from './store.ts';
import type { Trust } from './trust.ts';

interface Approval { settle(agreed: boolean): void }
interface Worker { config: AgentConfig; runner: Runner | null; host: Host | null; runId: string; approvals: Map<string, Approval>; queue: Promise<unknown>; stops: number }
interface Remembered { acks: Record<string, { ack: Ack; at: number }> }
const REMEMBER = 3 * 24 * 3600_000;
const STREAM_GAP = 150;

export interface WorldOptions {
  config: Config; store: Store; trust: Trust; mask: Mask;
  tools(agentId: string): { url: string; token: string };
  onEvent(event: WorldEvent): void;
  onDevices(): void;
}

/** What to say aloud: plain, short, and never code. */
export function spoken(text: string): string {
  const plain = text.replace(/```[\s\S]*?(?:```|$)/g, ' ').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/^[#>\-*\d.\s]+/gm, '').replace(/[*_`~]/g, '').replace(/\s+/g, ' ').trim();
  const sentences = plain.match(/[^.!?]+(?:[.!?]+(?=\s|$)|$)|\S+/g) ?? [];
  let result = '';
  for (const sentence of sentences) {
    if (result && (result + sentence).length > 260) break;
    result += sentence;
  }
  return result.length > 300 ? `${result.slice(0, 299)}…` : result.trim();
}

export function createWorld({ config, store, trust, mask, tools, onEvent, onDevices }: WorldOptions) {
  let state: WorldState = store.read('state.json', emptyState());
  let saving: NodeJS.Timeout | undefined;
  const sessions = store.read<Record<string, string>>('sessions.json', {});
  const remembered = store.read<Remembered>('commands.json', { acks: {} });
  const running = new Map<string, Promise<Ack>>();
  const streams = new Map<string, { timer: NodeJS.Timeout; body: WorldEventBody }>();
  const workers = new Map<string, Worker>();
  const endings = new Set<Promise<unknown>>();
  let closed = false;

  const save = () => {
    saving ??= setTimeout(() => { saving = undefined; store.write('state.json', state); }, 500);
  };
  function publish(agentId: string, body: WorldEventBody) {
    const event = { ...mask.deep(body), seq: state.seq + 1, at: Date.now(), agentId } as WorldEvent;
    state = applyEvent(state, event);
    save();
    onEvent(event);
  }
  /** Growing text and output is sent a few times a second, not once per word. */
  function emit(agentId: string, body: WorldEventBody) {
    const key = body.type === 'message' ? `${agentId}:m:${body.message.id}` : body.type === 'terminal' && body.run.exitCode === null ? `${agentId}:t:${body.run.id}` : null;
    const flushTerminal = body.type === 'terminal' && body.run.exitCode !== null;
    if (flushTerminal) { const live = `${agentId}:t:${body.run.id}`; clearTimeout(streams.get(live)?.timer); streams.delete(live); }
    if (!key) { publish(agentId, body); if (body.type === 'terminal') countTests(agentId, body.run.command, body.run.output); return; }
    const pending = streams.get(key);
    if (pending) { pending.body = body; return; }
    publish(agentId, body);
    const entry = { body, timer: setTimeout(() => {
      streams.delete(key);
      if (entry.body !== body) publish(agentId, entry.body);
    }, STREAM_GAP) };
    streams.set(key, entry);
  }
  function flushMessages(agentId: string) {
    for (const [key, { timer, body }] of streams) {
      if (!key.startsWith(`${agentId}:m:`)) continue;
      clearTimeout(timer); streams.delete(key); publish(agentId, body);
    }
  }
  function countTests(agentId: string, command: string, output: string) {
    if (!/\b(?:test|jest|vitest|pytest|mocha|playwright|cargo|go)\b/.test(command)) return;
    const count = (...patterns: RegExp[]) => {
      for (const pattern of patterns) { const match = [...output.matchAll(pattern)].at(-1); if (match) return Number(match[1]); }
      return null;
    };
    const passed = count(/^\s*(?:ℹ|#)\s*pass (\d+)/gm, /(\d+) (?:passed|passing)/g), failed = count(/^\s*(?:ℹ|#)\s*fail (\d+)/gm, /(\d+) (?:failed|failing)/g);
    if (passed !== null || failed !== null) publish(agentId, { type: 'tests', tests: { passed: passed ?? 0, failed: failed ?? 0, running: false, command } });
  }

  const profile = (agent: AgentConfig): AgentProfile => ({
    id: agent.id, name: agent.name, kind: agent.kind, role: agent.role, color: agent.color, seat: agent.seat,
    pitch: agent.pitch, ...(agent.voiceId ? { voiceId: agent.voiceId } : {}), project: agent.project, owner: config.owner,
  });
  const settledStatus = (id: string) => (state.agents[id]?.needs.length ? 'waiting' as const : 'idle' as const);

  function hire(worker: Worker): Runner {
    const { config: agent } = worker, { id } = agent;
    worker.runId = randomUUID();
    const { runId } = worker;
    // A stopped program can still send a few last lines. They must not change the picture.
    const current = () => worker.runId === runId && worker.runner !== null;
    const host: Host = worker.host = {
      profile: profile(agent), cwd: agent.cwd, runId, tools: tools(id), session: sessions[id] ?? null,
      ...(agent.command ? { command: agent.command } : {}), ...(agent.env ? { env: agent.env } : {}), ...(agent.model ? { model: agent.model } : {}),
      saveSession(session) { sessions[id] = session; store.write('sessions.json', sessions); },
      emit(body) { if (current()) emit(id, body); },
      approve(flag, detail) { return current() ? requestApproval(worker, flag, detail) : Promise.resolve(false); },
      finished(text) {
        if (!current()) return;
        flushMessages(id);
        const status = settledStatus(id);
        publish(id, { type: 'status', status, headline: status === 'waiting' ? state.agents[id]!.needs[0]!.title : 'Finished. Ready for more.' });
        const line = spoken(text);
        // A question is already spoken when it is asked.
        if (line && status === 'idle') publish(id, { type: 'say', id: randomUUID(), text: line });
      },
      failed(reason) {
        if (!current()) return;
        flushMessages(id);
        for (const [needId, approval] of worker.approvals) {
          approval.settle(false);
          publish(id, { type: 'need.settled', needId, outcome: 'interrupted', device: 'this computer' });
        }
        publish(id, { type: 'status', status: 'failed', headline: reason.slice(0, 200) });
        const short = line(reason, 160);
        // The first sentence says what is wrong. The rest, which may hold a command to type, is on the screen.
        publish(id, { type: 'say', id: randomUUID(), text: `I'm stuck. ${/^.+?[.!?](?=\s|$)/.exec(short)?.[0] ?? short}` });
      },
    };
    worker.runner = agent.kind === 'codex' ? createCodex(host) : createClaude(host);
    return worker.runner;
  }

  function raise(id: string, need: Need) {
    publish(id, { type: 'need', need });
    publish(id, { type: 'status', status: 'waiting', headline: need.title });
    publish(id, { type: 'say', id: randomUUID(), text: need.kind === 'approval' ? `I need your okay. ${need.title}.` : need.title });
  }
  function requestApproval(worker: Worker, flag: Flag, detail: string): Promise<boolean> {
    const needId = randomUUID(), { id } = worker.config;
    return new Promise((resolve) => {
      worker.approvals.set(needId, { settle(agreed) { worker.approvals.delete(needId); resolve(agreed); } });
      raise(id, { id: needId, kind: 'approval', title: flag.title, detail: detail.slice(0, 4000), critical: true, category: flag.category,
        at: Date.now(), options: [{ id: 'approve', label: 'Approve' }, { id: 'decline', label: 'Decline' }] });
    });
  }

  /** Sends to one agent happen in order, so two quick messages cannot overtake each other. */
  const inOrder = (worker: Worker, task: () => Promise<void>) => {
    const { stops } = worker;
    // A message sent before a stop must not start the agent again after it.
    const run = async () => { if (worker.stops === stops) await task(); };
    worker.queue = worker.queue.then(run, run);
  };
  async function deliver(worker: Worker, text: string) {
    if (closed) return;
    const { id } = worker.config, runner = worker.runner ?? hire(worker), { runId } = worker;
    publish(id, { type: 'status', status: 'working', headline: 'Reading your message' });
    try { await runner.send(text); } catch (error) {
      if (worker.runId === runId) worker.host?.failed(error instanceof Error ? error.message : 'The agent could not start.');
    }
  }
  async function stop(worker: Worker, device: string): Promise<{ ended: number; left: number }> {
    const { runner, runId } = worker, { id } = worker.config;
    worker.stops += 1;
    if (!runner) {
      for (const need of state.agents[id]?.needs ?? []) publish(id, { type: 'need.settled', needId: need.id, outcome: 'stopped', device });
      publish(id, { type: 'stopped', processes: 0, device });
      return { ended: 0, left: 0 };
    }
    const { pid } = runner;
    worker.runner = null; worker.runId = '';
    for (const approval of worker.approvals.values()) approval.settle(false);
    // Processes end first. Closing politely would leave time for one more action.
    const ending = endProcesses(pid, runId);
    endings.add(ending);
    const result = await ending.finally(() => endings.delete(ending));
    runner.close();
    for (const [key, { timer }] of streams) if (key.startsWith(`${id}:`)) { clearTimeout(timer); streams.delete(key); }
    publish(id, { type: 'stopped', processes: result.ended, device });
    if (result.left) publish(id, { type: 'status', status: 'failed', headline: `${result.left} of its processes could not be ended.` });
    return result;
  }

  async function perform(command: Command, device: { id: string; name: string }, present: boolean): Promise<Ack> {
    const ack = (code: Ack['code'], message: string): Ack => ({ commandId: command.id, code, message });
    if (command.type === 'device.remove') {
      const removed = trust.remove(command.deviceId);
      onDevices();
      return ack(removed ? 'done' : 'gone', removed ? 'Device removed.' : 'That device was already removed.');
    }
    if (command.type === 'stop') {
      const chosen = command.agentId === null ? [...workers.values()] : [workers.get(command.agentId)].filter((worker) => worker !== undefined);
      if (!chosen.length) return ack('gone', 'That agent is not on this computer.');
      const results = await Promise.all(chosen.map((worker) => stop(worker, device.name)));
      const ended = results.reduce((sum, result) => sum + result.ended, 0), left = results.reduce((sum, result) => sum + result.left, 0);
      return left ? ack('refused', `${left} processes could not be ended.`) : ack('done', ended ? `Stopped. ${ended} processes ended.` : 'Nothing was running.');
    }
    const worker = workers.get(command.agentId);
    if (!worker) return ack('gone', 'That agent is not on this computer.');
    if (command.type === 'send') {
      const text = typeof command.text === 'string' ? command.text.trim().slice(0, LIMITS.text) : '';
      if (!text) return ack('invalid', 'The message was empty.');
      publish(command.agentId, { type: 'message', message: { id: command.id, from: 'you', text, at: Date.now() } });
      inOrder(worker, () => deliver(worker, text));
      return ack('done', 'Sent.');
    }
    if (command.type === 'answer') {
      const need = state.agents[command.agentId]?.needs.find(({ id }) => id === command.needId);
      if (!need) return ack('gone', 'That was already settled.');
      const option = need.options.find(({ id }) => id === command.choice);
      if (!option && (typeof command.text !== 'string' || !command.text.trim())) return ack('invalid', 'Pick one of the options.');
      if (need.kind === 'approval' && !option) return ack('invalid', 'Approve or decline this.');
      const approved = need.kind === 'approval' && option!.id === 'approve';
      if (approved && need.critical && !present) return ack('verify', 'Confirm with your fingerprint or face.');
      const approval = worker.approvals.get(need.id);
      const lost = need.kind === 'approval' && !approval;
      publish(command.agentId, { type: 'need.settled', needId: need.id, outcome: lost ? 'interrupted' : option?.label ?? 'Answered', device: device.name });
      if (need.kind === 'approval') {
        if (!approval) return ack('gone', 'The agent is no longer waiting for this.');
        const status = state.agents[command.agentId]!.needs.length ? 'waiting' : 'working';
        publish(command.agentId, { type: 'status', status, headline: approved ? 'Approved. Carrying on.' : 'Declined. Finding out what to do next.' });
        approval.settle(approved);
        return ack('done', approved ? 'Approved.' : 'Declined.');
      }
      const words = [option?.label, typeof command.text === 'string' && command.text.trim().slice(0, LIMITS.text)].filter(Boolean).join('. ');
      publish(command.agentId, { type: 'message', message: { id: command.id, from: 'you', text: words, at: Date.now() } });
      inOrder(worker, () => deliver(worker, `Answer to "${need.title}": ${words}`));
      return ack('done', 'Answered.');
    }
    return ack('invalid', 'This computer does not know that command. Update the connector.');
  }

  // Start with an honest picture: nothing survives from the last run except its history.
  const names = new Set(config.agents.map(({ id }) => id));
  state = { ...state, agents: Object.fromEntries(Object.entries(state.agents).filter(([id]) => names.has(id))) };
  for (const agent of config.agents) {
    workers.set(agent.id, { config: agent, runner: null, host: null, runId: '', approvals: new Map(), queue: Promise.resolve(), stops: 0 });
    const before = state.agents[agent.id];
    publish(agent.id, { type: 'agent', profile: profile(agent) });
    for (const need of before?.needs ?? []) {
      if (need.kind === 'approval') publish(agent.id, { type: 'need.settled', needId: need.id, outcome: 'interrupted', device: 'this computer' });
    }
    if (before && ['working', 'waiting'].includes(before.status)) {
      const asking = state.agents[agent.id]!.needs[0];
      publish(agent.id, { type: 'status', status: asking ? 'waiting' : 'stopped',
        headline: asking?.title ?? 'Interrupted when the connector restarted. Send a message to carry on.' });
    }
  }

  return {
    get state() { return state; },
    toolHost(id: string) {
      const worker = workers.get(id)!;
      return {
        cwd: worker.config.cwd,
        show: (canvas: Canvas) => publish(id, { type: 'canvas', canvas }),
        ask: (need: Need) => raise(id, need),
      };
    },
    /** Runs a command at most once, however many times it arrives. */
    async command(signed: SignedCommand): Promise<Ack> {
      const checked = await trust.check(signed);
      if (!checked.ok) return { commandId: checked.id, code: 'refused', message: checked.reason };
      if (closed) return { commandId: checked.command.id, code: 'offline', message: 'The connector is closing.' };
      const { command, device, present } = checked, key = `${device.id}:${command.id}`;
      const known = remembered.acks[key]?.ack ?? running.get(key);
      if (known) return known;
      const work = perform(command, device, present).then((ack) => {
        // A command that still needs a fingerprint has not run, so it may be sent again.
        if (ack.code !== 'verify') {
          for (const [id, { at }] of Object.entries(remembered.acks)) if (Date.now() - at > REMEMBER) delete remembered.acks[id];
          remembered.acks[key] = { ack, at: Date.now() };
          store.write('commands.json', remembered);
        }
        store.append('audit.jsonl', mask.deep({ at: new Date().toISOString(), device: device.name, command, result: ack.code }));
        return ack;
      }).finally(() => running.delete(key));
      running.set(key, work);
      return work;
    },
    stopAll: (device: string) => Promise.all([...workers.values()].map((worker) => stop(worker, device))),
    /** Takes no more commands, then waits until every program has been ended. */
    async close() {
      closed = true;
      await Promise.all([...workers.values()].filter(({ runner }) => runner).map((worker) => stop(worker, 'this computer')));
      await Promise.all(endings);
    },
    flush() { clearTimeout(saving); saving = undefined; store.write('state.json', state); },
  };
}
export type World = ReturnType<typeof createWorld>;
