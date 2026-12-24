import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import qrcode from 'qrcode-terminal';
import { alive } from './processes.ts';
import { startConnector } from './main.ts';
import { FIRST_PROJECT, rootAllowed } from './names.ts';
import { createStore, type Config } from './store.ts';

const [, , action = 'run', ...rest] = process.argv;
const option = (name: string) => { const at = rest.indexOf(`--${name}`); return at < 0 ? undefined : rest[at + 1]; };
const store = createStore();
const stop = (message: string): never => { console.error(message); process.exit(1); };
const readConfig = () => store.read<Config | null>('config.json', null) ?? stop('Run "npm run setup -- --server https://your-server" first.');

async function ask<T>(route: string): Promise<T> {
  const control = store.read<{ port: number; token: string; pid: number } | null>('control.json', null);
  if (!control || !alive(control.pid)) stop('The connector is not running. Start it with "npm start".');
  const response = await fetch(`http://127.0.0.1:${control!.port}${route}`, { method: 'POST', headers: { authorization: `Bearer ${control!.token}` } });
  if (!response.ok) stop('The connector did not accept that. Restart it and try again.');
  return await response.json() as T;
}
function showPairing(link: string) {
  console.log('\nScan this with your phone to pair it. It works once, for 10 minutes.\n');
  qrcode.generate(link, { small: true });
  console.log(`\n${link}\n`);
}

if (action === 'setup') {
  const previous = store.read<Config | null>('config.json', null);
  const server = option('server') ?? previous?.server ?? 'http://localhost:4600';
  if (!URL.canParse(server)) stop('Give the full server address, such as https://your-server.example');
  const workspace = path.resolve(option('project') ?? previous?.agents[0]?.cwd ?? path.join(os.homedir(), FIRST_PROJECT));
  fs.mkdirSync(workspace, { recursive: true });
  const config: Config = {
    server: new URL(server).origin, token: previous?.token ?? randomBytes(32).toString('base64url'), owner: previous?.owner ?? os.userInfo().username,
    agents: previous?.agents.map((agent) => (option('project') ? { ...agent, cwd: workspace, project: path.basename(workspace) } : agent)) ?? [
      { id: 'mira', name: 'Mira', kind: 'codex', role: 'Builder', color: '#e8742c', seat: 3, pitch: 0.7, project: path.basename(workspace), cwd: workspace },
      { id: 'theo', name: 'Theo', kind: 'claude', role: 'Scout', color: '#159a9c', seat: 4, pitch: 0.25, project: path.basename(workspace), cwd: workspace },
    ],
  };
  store.write('config.json', config);
  console.log(`Saved ${path.join(store.root, 'config.json')}`);
  console.log(`Server:  ${config.server}\nProject: ${config.agents[0]!.cwd}`);
  console.log('The server needs the same token as this computer. The README shows how to pass it without printing it.');
} else if (action === 'run') {
  const config = readConfig();
  const control = store.read<{ pid: number } | null>('control.json', null);
  if (control && control.pid !== process.pid && alive(control.pid) && !rest.includes('--force')) {
    stop(`A connector may already be running (process ${control.pid}). Stop it first, or add "-- --force" if it is not.`);
  }
  if (process.getuid?.() === 0 && !rootAllowed()) stop('Do not run agents as an administrator. Use your normal account.');
  const connector = await startConnector(config, store);
  if (!connector.trust.known().length) showPairing(connector.pair());
  let closing = false;
  const close = async () => {
    if (closing) return;
    closing = true;
    console.log('Stopping the agents.');
    await connector.close();
    fs.rmSync(path.join(store.root, 'control.json'), { force: true });
    process.exit(0);
  };
  process.on('SIGINT', close); process.on('SIGTERM', close);
} else if (action === 'pair') {
  showPairing((await ask<{ link: string }>('/pair')).link);
} else if (action === 'stop') {
  const results = await ask<{ ended: number; left: number }[]>('/stop');
  const left = results.reduce((sum, item) => sum + item.left, 0);
  console.log(`Every agent was told to stop. ${results.reduce((sum, item) => sum + item.ended, 0)} processes ended.`);
  if (left) stop(`${left} processes are still running.`);
} else if (action === 'status') {
  // Plain JSON, so another app such as a tray icon can manage this service.
  const control = store.read<{ pid: number } | null>('control.json', null);
  console.log(JSON.stringify(control && alive(control.pid) ? { running: true, ...await ask<object>('/status') } : { running: false }));
} else if (action === 'devices') {
  const remove = option('remove');
  if (remove) console.log((await ask<{ removed: boolean }>(`/devices/remove/${encodeURIComponent(remove)}`)).removed ? 'Removed.' : 'No device has that id.');
  else console.table(await ask('/devices'));
} else if (action === 'token') {
  // Written without a line break, for piping straight into the server's secret store.
  process.stdout.write(readConfig().token);
} else stop('Use setup, run, status, pair, devices, stop or token.');
