import fs from 'node:fs';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { WebSocketServer, type WebSocket } from 'ws';
import { createDeviceKey, exportPublicKey, pairingProof, randomId, sign } from '../shared/crypto.ts';
import type { Ack, CommandBody, FromConnector, SignedCommand } from '../shared/protocol.ts';
import { applyEvent, emptyState, type WorldState } from '../shared/state.ts';
import { startConnector } from '../src/main.ts';
import { createStore, type AgentConfig, type Config } from '../src/store.ts';
import type { Trust } from '../src/trust.ts';
import { startScriptedModel, type Step } from './scripted-model.ts';

const root = path.resolve(import.meta.dirname, '..');
const TOKEN = 'test-token-that-is-long-enough-to-use';
export const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
export async function until<T>(check: () => T | undefined | null | false, what: string, limit = 30_000): Promise<T> {
  const end = Date.now() + limit;
  for (;;) {
    const value = check();
    if (value) return value;
    if (Date.now() > end) throw new Error(`Timed out waiting for ${what}`);
    await wait(25);
  }
}
// Codex refuses to run from the system's temporary folder, so tests use one beside the project.
export function temporaryFolder() {
  const base = path.join(os.homedir(), '.cache', 'agent-connector-tests');
  fs.mkdirSync(base, { recursive: true });
  return fs.mkdtempSync(path.join(base, 'run-'));
}

/** Real agent programs, pointed at a scripted model and kept away from this computer's own settings. */
export function agentConfig(kind: 'codex' | 'claude', modelUrl: string, folder: string): AgentConfig {
  const cwd = path.join(folder, 'project'), settings = path.join(folder, kind);
  fs.mkdirSync(cwd, { recursive: true }); fs.mkdirSync(settings, { recursive: true });
  const base = { project: 'Demo', cwd };
  if (kind === 'codex') {
    return { ...base, id: 'builder', name: 'Builder', kind, role: 'Builder', color: '#e8742c', seat: 3, pitch: 0.7,
      command: [process.execPath, path.join(root, 'node_modules/@openai/codex/bin/codex.js'), '-c', 'model_provider="scripted"', '-c', 'model="scripted"',
        '-c', `model_providers.scripted={name="scripted",base_url="${modelUrl}/v1",wire_api="responses"}`],
      env: { CODEX_HOME: settings } };
  }
  return { ...base, id: 'scout', name: 'Scout', kind, role: 'Scout', color: '#159a9c', seat: 4, pitch: 0.25,
    env: { CLAUDE_CONFIG_DIR: settings, ANTHROPIC_BASE_URL: modelUrl, ANTHROPIC_API_KEY: 'scripted', ANTHROPIC_AUTH_TOKEN: '',
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1', NO_PROXY: '127.0.0.1', IS_SANDBOX: '1' } };
}

/** The least a server must do: accept the connector, follow its events and pass commands on. */
async function startRelay(port = 0) {
  const server = http.createServer(), sockets = new WebSocketServer({ server });
  let link: WebSocket | null = null, state: WorldState = emptyState();
  const acks: Ack[] = [];
  sockets.on('connection', (socket, request) => {
    if (request.headers.authorization !== `Bearer ${TOKEN}`) { socket.close(); return; }
    socket.on('message', (data) => {
      const message = JSON.parse(String(data)) as FromConnector;
      if (message.t === 'hello') { link = socket; state = message.state; }
      else if (message.t === 'event') state = applyEvent(state, message.event);
      else if (message.t === 'ack') acks.push(message.ack);
    });
    socket.on('close', () => { if (link === socket) link = null; });
  });
  await new Promise<void>((resolve) => server.listen(port, '127.0.0.1', resolve));
  return {
    acks, port: (server.address() as AddressInfo).port,
    get state() { return state; }, get online() { return link !== null; },
    send: (command: SignedCommand) => link!.send(JSON.stringify({ t: 'command', command })),
    async close() { sockets.clients.forEach((socket) => socket.terminate()); server.closeAllConnections(); await new Promise((resolve) => server.close(resolve)); },
  };
}

export async function pair(trust: Trust, link: string, name = 'Test phone') {
  const keys = await createDeviceKey(), publicKey = await exportPublicKey(keys.publicKey), deviceId = randomId();
  const request = { deviceId, publicKey, name };
  const result = await trust.pair({ ...request, proof: await pairingProof(new URL(link).hash.slice('#pair='.length), request) });
  return {
    deviceId, result,
    async signed(body: CommandBody): Promise<SignedCommand> {
      const text = JSON.stringify({ ...body, id: randomId(), at: Date.now() });
      return { deviceId, body: text, signature: await sign(keys.privateKey, text) };
    },
  };
}

export async function startStack({ codex, claude }: { codex?: Step[]; claude?: Step[] }) {
  const folder = temporaryFolder();
  const models = { codex: codex && await startScriptedModel(codex), claude: claude && await startScriptedModel(claude) };
  let relay = await startRelay();
  const { port } = relay;
  const config: Config = { server: `http://localhost:${port}`, token: TOKEN, owner: 'tester', agents: [
    ...(models.codex ? [agentConfig('codex', models.codex.url, folder)] : []),
    ...(models.claude ? [agentConfig('claude', models.claude.url, folder)] : []),
  ] };
  const store = createStore(path.join(folder, 'home'));
  let connector = await startConnector(config, store, () => {});
  await until(() => relay.online, 'the connector');
  const phone = await pair(connector.trust, connector.pair());
  return {
    folder, models, phone, project: path.join(folder, 'project'),
    get connector() { return connector; }, get relay() { return relay; },
    agent: (id: string) => relay.state.agents[id]!,
    async send(body: CommandBody): Promise<Ack> {
      const command = await phone.signed(body), { id } = JSON.parse(command.body) as { id: string };
      relay.send(command);
      return until(() => relay.acks.find(({ commandId }) => commandId === id), `an answer to ${body.type}`);
    },
    async restartConnector() {
      await connector.close();
      await until(() => !relay.online, 'the old connection to close');
      connector = await startConnector(config, store, () => {});
      await until(() => relay.online, 'the connector');
    },
    async dropServer() { await relay.close(); },
    async resumeServer() { relay = await startRelay(port); await until(() => relay.online, 'the connector'); },
    async close() {
      await connector.close(); await relay.close();
      models.codex?.close(); models.claude?.close();
      fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    },
  };
}
