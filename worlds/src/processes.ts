import { execFile } from 'node:child_process';
import fs from 'node:fs';
import { promisify } from 'node:util';
import { RUN_MARKER } from './names.ts';

const run = promisify(execFile);
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export function alive(pid: number): boolean {
  if (process.platform === 'linux') {
    try { return !/^State:\s+[ZX]/m.test(fs.readFileSync(`/proc/${pid}/status`, 'utf8')); } catch { return false; }
  }
  try { process.kill(pid, 0); return true; } catch { return false; }
}

async function descendants(root: number): Promise<number[]> {
  const { stdout } = await run('ps', ['-A', '-o', 'pid=,ppid=']);
  const children = new Map<number, number[]>();
  for (const line of stdout.trim().split('\n')) {
    const [pid, parent] = line.trim().split(/\s+/).map(Number) as [number, number];
    children.set(parent, [...(children.get(parent) ?? []), pid]);
  }
  const found: number[] = [], queue = [root];
  while (queue.length) for (const child of children.get(queue.shift()!) ?? []) { found.push(child); queue.push(child); }
  return found;
}

function marked(run: string): number[] {
  if (process.platform !== 'linux') return [];
  const found: number[] = [];
  for (const name of fs.readdirSync('/proc')) {
    if (!/^\d+$/.test(name) || Number(name) === process.pid) continue;
    try {
      if (fs.readFileSync(`/proc/${name}/environ`, 'utf8').split('\0').includes(`${RUN_MARKER}=${run}`)) found.push(Number(name));
    } catch { /* Another user's process, or one that has just ended. */ }
  }
  return found;
}

const signal = (pid: number, name: NodeJS.Signals) => { try { process.kill(pid, name); } catch { /* Already ended. */ } };

/** Ends an agent and the programs under it, then checks they are gone. Only Linux can also find programs that detached. */
export async function endProcesses(root: number | undefined, runId: string): Promise<{ ended: number; left: number }> {
  if (process.platform === 'win32') {
    if (!root || !alive(root)) return { ended: 0, left: 0 };
    const { stdout } = await run('taskkill', ['/PID', String(root), '/T', '/F']).catch((error) => ({ stdout: String(error.stdout ?? '') }));
    await wait(200);
    return { ended: stdout.split('\n').filter((line) => /PID/i.test(line)).length, left: alive(root) ? 1 : 0 };
  }
  const seen = new Set<number>();
  const collect = async () => {
    const list = new Set([...(root ? [root, ...await descendants(root)] : []), ...marked(runId)]);
    const running = [...list].filter(alive);
    running.forEach((pid) => seen.add(pid));
    return running;
  };
  (await collect()).forEach((pid) => signal(pid, 'SIGTERM'));
  for (let i = 0; i < 10 && [...seen].some(alive); i++) await wait(100);
  // A program can start another while it is being stopped, so look again until none are left.
  for (let round = 0; round < 5; round++) {
    const rest = new Set([...(await collect()), ...[...seen].filter(alive)]);
    if (!rest.size) break;
    rest.forEach((pid) => signal(pid, 'SIGKILL'));
    await wait(120);
  }
  const left = [...seen].filter(alive).length;
  return { ended: seen.size - left, left };
}
