import { randomBytes, timingSafeEqual } from 'node:crypto';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import qrcode from 'qrcode-terminal';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { WebSocket } from 'ws';
import type { FromConnector, ToConnector } from '../shared/protocol.ts';
import { createWorld } from './world.ts';
import { createMask } from './masks.ts';
import { serverOrigin, type Config, type Store } from './store.ts';
import { createTools } from './tools.ts';
import { createTrust } from './trust.ts';

/** Lengths are compared in bytes, because timingSafeEqual throws when they differ. */
function same(a: string, b: string) {
  return Buffer.byteLength(a) === Buffer.byteLength(b) && timingSafeEqual(Buffer.from(a), Buffer.from(b));
}
const HEARTBEAT = 20_000;

/** The pairing link as rows of 0 and 1, so another app can draw the code itself. */
function codeRows(link: string): string[] {
  let drawn = '';
  qrcode.generate(link, {}, (code) => { drawn = code; });
  return drawn.split('\n').map((row) => [...row.matchAll(/\x1b\[4([07])m {2}/g)].map(([, color]) => (color === '0' ? '1' : '0')).join(''));
}

/** Runs the agents on this computer and dials out to the server. It opens no port to the network. */
export async function startConnector(config: Config, store: Store, log: (text: string) => void = console.log, shutdown = () => {}) {
  const server = serverOrigin(config.server);
  const mask = createMask(process.env, [config.token]);
  const trust = createTrust(store, server);
  const agentTokens = new Map(config.agents.map(({ id }) => [id, randomBytes(24).toString('base64url')]));
  const control = randomBytes(24).toString('base64url');
  let socket: WebSocket | null = null, retry = 0, closed = false, refused = false, timer: NodeJS.Timeout | undefined, heartbeat: NodeJS.Timeout | undefined;

  const send = (message: FromConnector) => { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message)); };
  const announceDevices = () => send({ t: 'devices', devices: trust.known(), summaries: trust.summaries() });

  // Only programs on this computer can reach this address, and each agent has its own token.
  const local = http.createServer(async (request, response) => {
    const bearer = request.headers.authorization?.replace(/^Bearer /, '') ?? '';
    const json = (status: number, value: unknown) => response.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(value));
    if (request.url === '/tools') {
      const id = [...agentTokens].find(([, token]) => same(token, bearer))?.[0];
      if (!id) return json(401, { error: 'Unknown agent.' });
      if (request.method !== 'POST') return json(405, { error: 'Use POST.' });
      const server = createTools(world.toolHost(id));
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
      response.on('close', () => { void transport.close(); void server.close(); });
      await server.connect(transport as never);
      await transport.handleRequest(request, response);
      return;
    }
    if (!same(control, bearer) || request.method !== 'POST') return json(401, { error: 'Not allowed.' });
    if (request.url === '/pair') {
      const link = trust.openPairing();
      return json(200, { link, code: codeRows(link) });
    }
    if (request.url === '/shutdown') {
      // Windows gives a program no other way to end its agents before it stops.
      response.on('finish', shutdown);
      return json(200, { stopping: true });
    }
    if (request.url === '/stop') return json(200, await world.stopAll('this computer'));
    if (request.url === '/status') {
      return json(200, { pid: process.pid, server: config.server, connected: socket?.readyState === WebSocket.OPEN, refused, devices: trust.known().length,
        agents: Object.values(world.state.agents).map(({ id, name, kind, status, headline }) => ({ id, name, kind, status, headline })) });
    }
    if (request.url === '/devices') return json(200, trust.summaries());
    if (request.url?.startsWith('/devices/remove/')) {
      const removed = trust.remove(decodeURIComponent(request.url.slice(16)));
      announceDevices();
      return json(200, { removed });
    }
    json(404, { error: 'Not found.' });
  });
  await new Promise<void>((resolve) => local.listen(0, '127.0.0.1', resolve));
  const port = (local.address() as AddressInfo).port;

  const world = createWorld({
    config, store, trust, mask,
    tools: (id) => ({ url: `http://127.0.0.1:${port}/tools`, token: agentTokens.get(id)! }),
    onEvent: (event) => send({ t: 'event', event }),
    onDevices: announceDevices,
  });
  store.write('control.json', { port, token: control, pid: process.pid });

  function connect() {
    if (closed) return;
    const address = new URL('/connector', server);
    address.protocol = address.protocol === 'https:' ? 'wss:' : 'ws:';
    const link = socket = new WebSocket(address, { headers: { authorization: `Bearer ${config.token}` }, handshakeTimeout: 10_000, maxPayload: 1_000_000 });
    let answered = true;
    link.on('open', () => {
      retry = 0; refused = false;
      log(`Connected to ${config.server}`);
      send({ t: 'hello', name: os.hostname(), state: world.state, devices: trust.known(), summaries: trust.summaries() });
      heartbeat = setInterval(() => {
        if (!answered) { link.terminate(); return; }
        answered = false; link.ping();
      }, HEARTBEAT);
    });
    link.on('pong', () => { answered = true; });
    link.on('message', async (data) => {
      try {
        const message = JSON.parse(String(data)) as ToConnector;
        if (message.t === 'command') {
          const ack = await world.command(message.command);
          send({ t: 'ack', deviceId: message.command.deviceId, ack });
        } else if (message.t === 'pair') {
          const result = await trust.pair(message.request);
          if (result.ok) { log(`Paired ${message.request.name}.`); announceDevices(); }
          send({ t: 'pair.result', requestId: message.requestId, result });
        }
      } catch (error) {
        // One bad message must not end the connector and leave its agents running alone.
        log(`A message from the server could not be used: ${mask.text(error instanceof Error ? error.message : String(error))}`);
      }
    });
    link.on('unexpected-response', (_request, response) => {
      refused = response.statusCode === 401;
      log(refused ? 'The server refused this computer. Check the token in config.json.' : `The server answered ${response.statusCode}.`);
      link.terminate();
    });
    link.on('error', () => {});
    link.on('close', () => {
      clearInterval(heartbeat);
      if (closed) return;
      const delay = Math.min(30_000, 500 * 2 ** retry++) * (0.75 + Math.random() / 2);
      if (retry === 1) log('Lost the server. Agents keep working, and this will keep trying to reconnect.');
      timer = setTimeout(connect, delay);
    });
  }
  connect();

  return {
    world, trust, pair: () => trust.openPairing(),
    async close() {
      closed = true;
      clearTimeout(timer); clearInterval(heartbeat);
      await world.close();
      // A full disk must not turn a clean stop into a failure, which would start the connector again.
      try { world.flush(); } catch { log('The last changes could not be saved.'); }
      socket?.terminate();
      local.closeAllConnections();
      await new Promise((resolve) => local.close(resolve));
    },
  };
}
