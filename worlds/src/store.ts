import fs from 'node:fs';
import path from 'node:path';
import { home } from './names.ts';

export interface AgentConfig {
  id: string; name: string; kind: 'codex' | 'claude'; role: string; color: string; seat: number; pitch: number;
  /** An ElevenLabs voice. Leave it out to use the server's default for this seat. */
  voiceId?: string;
  project: string;
  /** The project folder the agent starts in. */
  cwd: string;
  model?: string;
  /** Overrides the program to run, for example ["/opt/codex/bin/codex"]. */
  command?: string[];
  env?: Record<string, string>;
}
export interface Config { server: string; token: string; owner: string; agents: AgentConfig[] }

/** Everything the agents show goes to the server, so only this computer may be reached without encryption. */
export function serverOrigin(address: string): string {
  const url = URL.canParse(address) ? new URL(address) : null;
  if (url?.protocol === 'https:' || (url?.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname))) return url.origin;
  throw new Error('Give the full server address, starting with https://, such as https://your-server.example');
}

export function createStore(root = home()) {
  fs.mkdirSync(root, { recursive: true, mode: 0o700 });
  const file = (name: string) => path.join(root, name);
  return {
    root,
    read<T>(name: string, fallback: T): T {
      try { return JSON.parse(fs.readFileSync(file(name), 'utf8')) as T; } catch (error) {
        if ((error as NodeJS.ErrnoException).code === 'ENOENT') return fallback;
        throw new Error(`${file(name)} could not be read. Fix or remove it, then try again.`);
      }
    },
    /** Writes a whole file or nothing, so a power cut cannot leave half a file. */
    write(name: string, value: unknown) {
      const temporary = file(`${name}.${process.pid}.tmp`);
      fs.writeFileSync(temporary, `${JSON.stringify(value, null, 2)}\n`, { mode: 0o600 });
      fs.renameSync(temporary, file(name));
    },
    append(name: string, value: unknown) { fs.appendFileSync(file(name), `${JSON.stringify(value)}\n`, { mode: 0o600 }); },
  };
}
export type Store = ReturnType<typeof createStore>;
