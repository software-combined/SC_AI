import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

/** Folders that hold agent programs but are missing from the PATH of a service that starts at sign-in. */
function programFolders(platform = process.platform, env = process.env, home = os.homedir()): string[] {
  const own = path.join(home, '.local', 'bin');
  if (platform === 'win32') {
    // The desktop app keeps each Codex build in its own folder. Use the newest.
    const builds = env.LOCALAPPDATA ? path.join(env.LOCALAPPDATA, 'OpenAI', 'Codex', 'bin') : '';
    if (!builds || !fs.existsSync(builds)) return [own];
    const changed = (folder: string) => fs.statSync(folder).mtimeMs;
    return [own, ...fs.readdirSync(builds, { withFileTypes: true }).filter((item) => item.isDirectory())
      .map((item) => path.join(builds, item.name)).sort((a, b) => changed(b) - changed(a))];
  }
  const apps = platform !== 'darwin' ? [] : [path.join(home, 'Applications'), '/Applications'].flatMap((root) =>
    ['ChatGPT.app', 'Codex.app'].flatMap((app) => ['Contents/Resources/codex-cli/bin', 'Contents/Resources']
      .map((inside) => path.join(root, app, inside)).filter((folder) => fs.existsSync(path.join(folder, 'codex')))));
  return [own, '/opt/homebrew/bin', '/usr/local/bin', ...apps];
}

/** The person's own PATH comes first, so nothing they set up is replaced. */
export function programPath(...from: Parameters<typeof programFolders>): string {
  const current = ((from[1] ?? process.env).PATH ?? '').split(path.delimiter).filter(Boolean);
  return [...new Set([...current, ...programFolders(...from)])].join(path.delimiter);
}

/** Where a program is, or null when this computer does not have it. */
export function findProgram(name: string, platform = process.platform, env = process.env): string | null {
  const endings = platform === 'win32' ? ['.exe', '.cmd'] : [''];
  for (const folder of (env.PATH ?? '').split(path.delimiter).filter(Boolean)) {
    for (const ending of endings) {
      const file = path.join(folder, name + ending);
      // An app alias on Windows can be started but not opened, so this only asks if it is listed.
      try { if (!fs.lstatSync(file).isDirectory()) return file; } catch { /* It is not here, or this folder cannot be read. */ }
    }
  }
  return null;
}
