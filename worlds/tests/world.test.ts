import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { it, type TestContext } from 'node:test';
import { WebSocketServer } from 'ws';
import type { CommandBody, FromConnector } from '../shared/protocol.ts';
import type { WorldEvent } from '../shared/state.ts';
import { createWorld } from '../src/world.ts';
import { startConnector } from '../src/main.ts';
import { createMask } from '../src/masks.ts';
import { alive } from '../src/processes.ts';
import { createStore, type AgentConfig } from '../src/store.ts';
import { createTrust } from '../src/trust.ts';
import { agentConfig, pair, temporaryFolder, until, wait } from './helpers.ts';

// Stands in for Codex. The words of each message choose what it does.
const PROGRAM = `
const fs = require('node:fs'), signedOut = process.argv.includes('signed-out');
fs.appendFileSync('pids', process.pid + '\\n');
if (process.argv.includes('broken')) { console.error('starting\\n\\x1b[31m2026-12-29T01:02:03Z ERROR config.toml: unknown setting'); process.exit(1); }
process.on('SIGTERM', () => setTimeout(() => process.exit(0), 200));
const send = (message) => console.log(JSON.stringify(message));
const done = () => send({ method: 'turn/completed', params: { turn: { status: 'completed' } } });
const ask = (id, itemId) => send({ id, method: 'item/fileChange/requestApproval', params: { itemId, threadId: 'helper' } });
require('node:readline').createInterface({ input: process.stdin }).on('line', (line) => {
  const { id, method, params, result } = JSON.parse(line);
  if (id === undefined) return;
  if (!method) { fs.appendFileSync('answers', id + ' ' + result.decision + '\\n'); if (id === 'known') ask('unknown', 'never-described'); else done(); return; }
  if (method === 'turn/steer') process.exit(1);
  // Slower than the program before it takes to end, so the two overlap.
  if (method === 'account/read' && signedOut) { setTimeout(() => send({ id, result: { requiresOpenaiAuth: true, account: null } }), 500); return; }
  send({ id, result: method === 'thread/start' ? { thread: { id: 'thread' } } : {} });
  if (method !== 'turn/start') return;
  const text = params.input[0].text;
  if (text === 'talk') setInterval(() => send({ method: 'item/agentMessage/delta', params: { itemId: 'talking', delta: 'word ' } }), 10);
  else if (text === 'hold') send({ method: 'turn/started', params: { turn: { id: 'turn' } } });
  else if (text === 'patch') {
    send({ method: 'item/started', params: { threadId: 'helper', item: { id: 'described', type: 'fileChange', changes: [{ path: '/home/person/.ssh/config', kind: { type: 'update' } }] } } });
    ask('known', 'described');
  } else done();
});`;
const fakeCodex = (id: string, cwd: string, ...args: string[]): AgentConfig => ({ id, name: id, kind: 'codex', role: '', color: '', seat: 0, pitch: 0, project: '', cwd,
  command: [process.execPath, '-e', PROGRAM, '--', ...args] });
const lines = (folder: string, name: string) => (fs.existsSync(path.join(folder, name)) ? fs.readFileSync(path.join(folder, name), 'utf8').trim().split('\n') : []);
const running = (folder: string) => lines(folder, 'pids').map(Number).filter(alive);

/** One world with stand-in agents and a paired phone, without a server. */
async function smallWorld(context: TestContext, agents: (folder: string) => AgentConfig[]) {
  const folder = temporaryFolder(), store = createStore(folder), trust = createTrust(store, 'https://server.example');
  const events: WorldEvent[] = [];
  const world = createWorld({ store, trust, mask: createMask({}), onDevices() {}, onEvent: (event) => events.push(event),
    config: { server: 'https://server.example', token: '', owner: 'tester', agents: agents(folder) },
    tools: () => ({ url: 'http://127.0.0.1:9', token: 'unused' }) });
  context.after(async () => {
    await world.stopAll('test');
    for (const pid of running(folder)) process.kill(pid, 'SIGKILL');
    world.flush(); fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  });
  const phone = await pair(trust, trust.openPairing());
  const command = async (body: CommandBody) => world.command(await phone.signed(body));
  const failures = () => events.flatMap((event) => (event.type === 'status' && event.status === 'failed' ? [event.headline] : []));
  return { folder, world, events, failures, command, send: (agentId: string, text: string) => command({ type: 'send', agentId, text }) };
}

it('keeps the words of two busy agents apart', async (context) => {
  const { events, send } = await smallWorld(context, (folder) => [fakeCodex('talker', folder), fakeCodex('worker', folder)]);
  const finished = () => events.filter((event) => event.agentId === 'worker' && event.type === 'status' && event.status === 'idle').length;
  await send('talker', 'talk');
  await until(() => events.some((event) => event.type === 'message' && event.message.id === 'talking'), 'the first words');
  for (let turn = 1; turn <= 5; turn++) { await send('worker', 'work'); await until(() => finished() === turn, 'the worker to finish'); }
  const heard = events.filter((event) => event.type === 'message' && event.message.id === 'talking');
  assert.deepEqual([...new Set(heard.map(({ agentId }) => agentId))], ['talker']);
});

it('recovers when Codex ends in the middle of a follow-up', async (context) => {
  const { world, failures, send } = await smallWorld(context, (folder) => [fakeCodex('worker', folder)]);
  await send('worker', 'hold');
  await until(() => world.state.agents.worker!.headline === 'Thinking', 'the turn to start');
  await send('worker', 'more');
  await until(() => failures().length, 'the failure');
  await send('worker', 'work');
  await until(() => world.state.agents.worker!.status === 'idle', 'the agent to return', 5000);
});

it('gives the real reason when a start fails, and leaves nothing running', async (context) => {
  const { folder, failures, send } = await smallWorld(context, (cwd) => [fakeCodex('worker', cwd, 'signed-out')]);
  await Promise.all([send('worker', 'one'), send('worker', 'two')]);
  await until(() => failures().length >= 2 && lines(folder, 'pids').length === 2, 'both messages to fail');
  assert.deepEqual([...new Set(failures())], ['Codex is not signed in. Run "codex login" on this computer.']);
  await until(() => !running(folder).length, 'both programs to end', 3000);
});

it('says what stopped Codex, on screen and aloud', async (context) => {
  const { events, failures, send } = await smallWorld(context, (cwd) => [fakeCodex('worker', cwd, 'broken')]);
  await send('worker', 'one');
  await until(() => failures().length, 'the failure');
  assert.equal(failures()[0], 'Codex stopped: config.toml: unknown setting');
  assert.ok(events.some((event) => event.type === 'say' && event.text === "I'm stuck. Codex stopped: config.toml: unknown setting"));
});

it('says when Codex is not installed', async (context) => {
  const { command: _, ...agent } = fakeCodex('worker', temporaryFolder());
  const { events, failures, send } = await smallWorld(context, () => [agent]), before = process.env.PATH;
  process.env.PATH = agent.cwd;
  context.after(() => { process.env.PATH = before; fs.rmSync(agent.cwd, { recursive: true, force: true }); });
  await send('worker', 'one');
  await until(() => failures().length, 'the failure');
  assert.match(failures()[0]!, /^Codex is not installed on this computer\. Install/);
  assert.ok(events.some((event) => event.type === 'say' && event.text === "I'm stuck. Codex is not installed on this computer."));
});

it('says when Claude Code is not signed in', async (context) => {
  const { events, failures, send } = await smallWorld(context, (folder) => {
    const agent = agentConfig('claude', 'http://127.0.0.1:9', folder);
    return [{ ...agent, env: { ...agent.env, ANTHROPIC_API_KEY: '', CLAUDE_CODE_OAUTH_TOKEN: '' } }];
  });
  await send('scout', 'one');
  await until(() => failures().length, 'the failure');
  assert.match(failures()[0]!, /^Claude Code is not signed in on this computer\. .+ run "claude", then type \/login\.$/);
  assert.ok(events.some((event) => event.type === 'say' && event.text === "I'm stuck. Claude Code is not signed in on this computer."));
});

it('checks file changes from helpers, and asks when it cannot see them', async (context) => {
  const { folder, world, command, send } = await smallWorld(context, (cwd) => [fakeCodex('worker', cwd)]);
  await send('worker', 'patch');
  for (const category of ['credentials', 'delete']) {
    const need = await until(() => world.state.agents.worker!.needs[0], 'the approval', 3000);
    assert.equal(need.category, category);
    assert.equal((await command({ type: 'answer', agentId: 'worker', needId: need.id, choice: 'decline' })).code, 'done');
  }
  await until(() => lines(folder, 'answers').length === 2, 'both answers');
  assert.deepEqual(lines(folder, 'answers'), ['known decline', 'unknown decline']);
});

it('withdraws an approval when its agent fails', async (context) => {
  const { folder, world, send } = await smallWorld(context, (cwd) => [fakeCodex('worker', cwd)]);
  await send('worker', 'patch');
  await until(() => world.state.agents.worker!.needs[0], 'the approval');
  process.kill(running(folder)[0]!, 'SIGKILL');
  await until(() => world.state.agents.worker!.status === 'failed', 'the failure');
  assert.deepEqual(world.state.agents.worker!.needs, []);
});

it('starts nothing while it is closing', async (context) => {
  const server = new WebSocketServer({ port: 0, host: '127.0.0.1' }), folder = temporaryFolder();
  await new Promise((resolve) => server.once('listening', resolve));
  const { port } = server.address() as { port: number };
  const connector = await startConnector({ server: `http://127.0.0.1:${port}`, token: 'unused', owner: 'tester', agents: [fakeCodex('worker', folder)] }, createStore(folder), () => {});
  context.after(() => { for (const pid of running(folder)) process.kill(pid, 'SIGKILL'); server.close(); fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); });
  const phone = await pair(connector.trust, connector.pair()), work = () => phone.signed({ type: 'send', agentId: 'worker', text: 'work' });
  await connector.world.command(await work());
  await until(() => connector.world.state.agents.worker!.status === 'idle', 'the first turn');
  const late = await work(), closing = connector.close();
  assert.equal((await connector.world.command(late)).code, 'offline');
  await closing;
  await wait(300);
  assert.equal(lines(folder, 'pids').length, 1);
  assert.deepEqual(running(folder), []);
});

it('finishes a stop that is under way before it closes', async (context) => {
  const { folder, world, command, send } = await smallWorld(context, (cwd) => [fakeCodex('worker', cwd)]);
  await send('worker', 'work');
  await until(() => world.state.agents.worker!.status === 'idle', 'the turn');
  const stopping = command({ type: 'stop', agentId: null });
  await wait(50);
  // Windows has no polite signal, so there the program can already be gone.
  if (process.platform !== 'win32') assert.equal(running(folder).length, 1);
  await world.close();
  assert.deepEqual(running(folder), []);
  await stopping;
});

it('carries on after a message it cannot use', async (context) => {
  const server = new WebSocketServer({ port: 0, host: '127.0.0.1' });
  await new Promise((resolve) => server.once('listening', resolve));
  const folder = temporaryFolder(), { port } = server.address() as { port: number }, seen: FromConnector[] = [];
  server.on('connection', (socket) => {
    socket.on('message', (data) => seen.push(JSON.parse(String(data)) as FromConnector));
    for (const text of ['not json', '{"t":"command"}', '{"t":"pair","requestId":"after","request":null}']) socket.send(text);
  });
  const connector = await startConnector({ server: `http://127.0.0.1:${port}`, token: 'unused', owner: 'tester', agents: [] }, createStore(folder), () => {});
  context.after(async () => { await connector.close(); server.close(); fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); });
  assert.ok(await until(() => seen.find((message) => message.t === 'pair.result'), 'the later answer'));
});

it('refuses a malformed token and carries on', async (context) => {
  const folder = temporaryFolder(), store = createStore(folder);
  const connector = await startConnector({ server: 'http://127.0.0.1:9', token: 'unused', owner: 'tester', agents: [] }, store, () => {});
  context.after(async () => { await connector.close(); fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); });
  const { port, token } = store.read('control.json', { port: 0, token: '' });
  const status = async (bearer: string) => (await fetch(`http://127.0.0.1:${port}/status`, { method: 'POST',
    headers: { authorization: `Bearer ${bearer}` }, signal: AbortSignal.timeout(3000) })).status;
  // As many characters as the real token, but more bytes.
  assert.equal(await status('é'.repeat(token.length)), 401);
  assert.equal(await status(token), 200);
});
