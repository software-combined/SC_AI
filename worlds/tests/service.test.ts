import assert from 'node:assert/strict';
import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { it, type TestContext } from 'node:test';
import type { Config } from '../src/store.ts';
import { findProgram, programPath } from '../src/programs.ts';
import { temporaryFolder, until } from './helpers.ts';

const CLI = path.resolve(import.meta.dirname, '../src/cli.ts');
const TOKEN = 'a-token-another-computer-chose';

function computer(context: TestContext) {
  const folder = temporaryFolder(), started: ChildProcess[] = [];
  const env = { ...process.env, WORLDS_HOME: folder, WORLDS_ALLOW_ROOT: '1' };
  const file = (name: string) => path.join(folder, name);
  context.after(() => {
    started.forEach((child) => child.kill('SIGKILL'));
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  });
  return {
    file,
    cli: (args: string[], input = '') => spawnSync(process.execPath, [CLI, ...args], { env, input, encoding: 'utf8' }),
    async start() {
      const child = spawn(process.execPath, [CLI, 'run'], { env, stdio: ['ignore', 'pipe', 'pipe'] });
      started.push(child);
      const said = { text: '' };
      child.stdout.on('data', (data) => { said.text += data; });
      const ended = new Promise<number | null>((resolve) => child.once('exit', resolve));
      return { said, ended };
    },
    async ask(route: string) {
      const { port, token } = JSON.parse(fs.readFileSync(file('control.json'), 'utf8')) as { port: number; token: string };
      const response = await fetch(`http://127.0.0.1:${port}${route}`, { method: 'POST', headers: { authorization: `Bearer ${token}` } });
      return await response.json() as Record<string, any>;
    },
  };
}

it('takes the access token from standard input and refuses a weak one', (context) => {
  const pc = computer(context);
  const setup = ['setup', '--server', 'https://server.example', '--project', pc.file('work'), '--token-stdin'];
  const weak = pc.cli(setup, 'short\n');
  assert.equal(weak.status, 1);
  assert.ok(!fs.existsSync(pc.file('config.json')));
  const saved = pc.cli(setup, `${TOKEN}\n`);
  assert.equal(saved.status, 0, saved.stderr);
  assert.ok(!(saved.stdout + saved.stderr).includes(TOKEN));
  assert.equal((JSON.parse(fs.readFileSync(pc.file('config.json'), 'utf8')) as Config).token, TOKEN);
});

it('runs as a service that another app can check, pair and stop', async (context) => {
  const pc = computer(context);
  pc.cli(['setup', '--server', 'http://localhost:9', '--project', pc.file('work')]);
  // A restart can give the old connector's number to another program. This one is certainly running.
  fs.writeFileSync(pc.file('control.json'), JSON.stringify({ port: 9, token: 'old', pid: process.pid }));
  assert.deepEqual(JSON.parse(pc.cli(['status']).stdout), { running: false });
  const first = await pc.start();
  await until(() => JSON.parse(fs.readFileSync(pc.file('control.json'), 'utf8')).token !== 'old', 'the connector');
  const status = await pc.ask('/status');
  assert.deepEqual([status.connected, status.refused, status.devices], [false, false, 0]);

  const second = await pc.start();
  assert.equal(await second.ended, 0, 'a second start must leave the first alone');

  const { link, code } = await pc.ask('/pair') as { link: string; code: string[] };
  assert.match(link, /^http:\/\/localhost:9\/#pair=/);
  assert.ok(code.length > 20 && code.every((row) => row.length === code.length && /^[01]+$/.test(row)), 'the code is a square');
  assert.ok(code[1]!.startsWith('01111111'), 'with a finder pattern inside a quiet edge');

  assert.deepEqual(await pc.ask('/shutdown'), { stopping: true });
  assert.equal(await first.ended, 0);
  assert.ok(!fs.existsSync(pc.file('control.json')));
  assert.ok(!first.said.text.includes('#pair='), 'a log must not hold a pairing link');
});

it('finds agent programs that a service start leaves off the PATH', { skip: process.platform === 'win32' && 'uses POSIX paths' }, (context) => {
  const pc = computer(context), builds = pc.file('OpenAI/Codex/bin');
  for (const [name, at] of [['old', 1], ['new', 2]] as const) {
    fs.mkdirSync(path.join(builds, name), { recursive: true });
    fs.utimesSync(path.join(builds, name), at, at);
  }
  const windows = programPath('win32', { PATH: '/mine', LOCALAPPDATA: pc.file('') }, '/home/person').split(path.delimiter);
  assert.deepEqual(windows, ['/mine', '/home/person/.local/bin', path.join(builds, 'new'), path.join(builds, 'old')]);
  assert.deepEqual(programPath('linux', { PATH: '/usr/local/bin' }, '/home/person').split(path.delimiter),
    ['/usr/local/bin', '/home/person/.local/bin', '/opt/homebrew/bin']);
});

it('finds a program with the endings Windows uses', (context) => {
  const pc = computer(context);
  for (const folder of ['folder/codex.exe', 'npm']) fs.mkdirSync(pc.file(folder), { recursive: true });
  for (const file of ['npm/codex.cmd', 'a-file']) fs.writeFileSync(pc.file(file), '');
  const env = { PATH: [pc.file('missing'), pc.file('a-file'), pc.file('folder'), pc.file('npm')].join(path.delimiter) };
  assert.equal(findProgram('codex', 'win32', env), pc.file('npm/codex.cmd'));
  assert.equal(findProgram('claude', 'win32', env), null);
});
