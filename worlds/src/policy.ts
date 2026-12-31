import path from 'node:path';
import { FOLDER, TOOLS } from './names.ts';

// Agents run with full access. These are the few actions that still wait for a person.
// This is a safeguard, not a wall: an agent could reach the same result in a way not listed here.
export type Category = 'deploy' | 'delete' | 'spend' | 'contact' | 'credentials';
export interface Flag { category: Category; title: string }

const TITLES: Record<Category, string> = {
  deploy: 'Release something to production',
  delete: 'Delete files outside the project',
  spend: 'Spend money',
  contact: 'Contact someone outside the project',
  credentials: 'Change passwords, keys or access',
};
const start = String.raw`(?:^|[\s;&|("'\x60/\\])`;
const command = (body: string) => new RegExp(start + body, 'i');

const COMMANDS: [Category, RegExp][] = [
  ['deploy', command(String.raw`(?:fly|flyctl)(?:\.exe)?\s+(?:deploy|launch|scale|apps\s+destroy|machines?\s+(?:destroy|run))\b`)],
  ['deploy', command(String.raw`(?:vercel|netlify)\b.*(?:--prod|deploy|promote)`)],
  ['deploy', command(String.raw`(?:kubectl|helm)\s.*\b(?:apply|delete|install|upgrade|rollout|scale)\b`)],
  ['deploy', command(String.raw`(?:terraform|tofu|pulumi|cdk|sam|serverless)\s.*\b(?:apply|destroy|up|deploy)\b`)],
  ['deploy', command(String.raw`(?:npm|pnpm|yarn|cargo|twine|gem)\s+(?:publish|upload|push)\b`)],
  ['deploy', command(String.raw`(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:deploy|release)\b`)],
  ['deploy', command(String.raw`docker\s+(?:image\s+)?push\b`)],
  ['deploy', command(String.raw`(?:wrangler|firebase|gcloud|heroku|az)\s.*\b(?:deploy|publish|release)\b`)],
  ['deploy', command(String.raw`git\b.*\spush\b.*(?:\s|:)(?:main|master|production|prod|release)(?=$|[\s;&|"'])`)],
  ['deploy', command(String.raw`git\b.*\spush\b.*(?:\s--force|\s-f\b|\s--mirror|\s--delete)`)],
  ['deploy', command(String.raw`gh\s+(?:pr\s+merge|release\s+create|workflow\s+run)\b`)],
  ['spend', command(String.raw`stripe\s`)],
  ['spend', command(String.raw`aws\s.*\b(?:run-instances|create-db-instance|purchase\S*|create-cluster)\b`)],
  ['contact', command(String.raw`(?:mail|mailx|sendmail|mutt|msmtp|swaks)\s`)],
  ['contact', command(String.raw`gh\s+(?:pr|issue)\s+(?:create|comment|review|close)\b`)],
  ['contact', /hooks\.slack\.com|api\.sendgrid\.com|api\.mailgun\.net|api\.twilio\.com|discord\.com\/api\/webhooks/i],
  ['credentials', command(String.raw`(?:passwd|chpasswd|usermod|useradd|userdel|visudo|sudo|doas)\b`)],
  ['credentials', command(String.raw`gh\s+(?:auth|secret|ssh-key|gpg-key)\b`)],
  ['credentials', command(String.raw`(?:ssh-keygen|ssh-copy-id)\b`)],
  ['credentials', command(String.raw`(?:aws\s+iam|gcloud\s.*\biam|az\s+(?:ad|role))\b`)],
  ['credentials', command(String.raw`(?:fly|flyctl|vercel|wrangler|heroku)\s.*\b(?:secrets?|env|tokens?|config:set)\b`)],
  ['credentials', command(String.raw`(?:security\s+add-|cmdkey|net\s+user|op\s+item\s+(?:create|edit|delete))`)],
];
// Reaching the connector's own folder could pair a device, so any mention of it asks.
const CREDENTIAL_WRITES = new RegExp(String.raw`(?:>|(?:^|[\s;&|(])(?:tee|cp|mv|install|ln|chmod|chown|sed\s+-i)\s)[^;&|\n]*(?:\.ssh|\.aws|\.gnupg|\.kube)[\\/]`, 'i');
const CREDENTIAL_FILES = /(?:^|[\\/])(?:\.ssh|\.aws|\.gnupg|\.kube)[\\/]|(?:^|[\\/])(?:authorized_keys|\.npmrc|\.netrc|\.git-credentials|auth\.json|\.credentials\.json)$/i;

const REMOVERS = new RegExp(start + String.raw`(?:rm|rmdir|unlink|shred|del|erase|rd|remove-item|trash)(?:\.exe)?\s+([^;&|\n]*)`, 'gi');
const BULK = [
  command(String.raw`find\s.*\s-delete\b`), command(String.raw`find\s.*-exec\s+rm\b`),
  command(String.raw`xargs\s.*\brm\b`), command(String.raw`(?:mkfs\S*|dd\s+.*of=|diskpart|format\s+[a-z]:)`),
  command(String.raw`rsync\s.*--delete`), /\b(?:drop|truncate)\s+(?:table|database|schema)\b/i,
  /shutil\.rmtree|fs\.rm(?:Sync|dir)?\s*\(|rimraf/i,
];

const inside = (root: string, target: string) => {
  const relative = path.relative(root, path.resolve(root, target));
  return relative !== '' && !relative.startsWith('..') && !path.isAbsolute(relative);
};

function deletesOutside(text: string, project: string, cwd: string): boolean {
  const moves = /(?:^|[\s;&|("'])(?:cd|pushd|set-location)\s/i.test(text);
  for (const match of text.matchAll(REMOVERS)) {
    const targets = (match[1] ?? '').split(/\s+/)
      .map((word) => word.replace(/^["'(]+|["')]+$/g, '')).filter((word) => word && !word.startsWith('-') && !/^\/[a-z]$/i.test(word));
    for (const target of targets) {
      // Anything the shell would still have to expand cannot be checked, so it asks.
      if (/[$`~%]/.test(target) || moves) return true;
      // Windows paths reached from Linux, such as through WSL, cannot be compared with the project.
      if (path.sep === '/' && target.includes('\\')) return true;
      if (!inside(project, path.resolve(cwd, target))) return true;
    }
  }
  return BULK.some((pattern) => pattern.test(text));
}

export function checkCommand(text: string, project: string, cwd = project): Flag | null {
  const flag = (category: Category): Flag => ({ category, title: TITLES[category] });
  for (const [category, pattern] of COMMANDS) if (pattern.test(text)) return flag(category);
  if (text.includes(FOLDER) || CREDENTIAL_WRITES.test(text)) return flag('credentials');
  return deletesOutside(text, project, cwd) ? flag('delete') : null;
}

export function checkFileWrite(file: string, project: string, deleted = false): Flag | null {
  const full = path.resolve(project, file);
  if (CREDENTIAL_FILES.test(full) || full.split(/[\\/]/).includes(FOLDER)) return { category: 'credentials', title: TITLES.credentials };
  if (deleted && !inside(project, full)) return { category: 'delete', title: TITLES.delete };
  return null;
}

/** Tools from connected services are judged by name, because their effects are not visible here. */
export function checkTool(server: string, tool: string): Flag | null {
  if (server === TOOLS) return null;
  const words = tool.replace(/([a-z])([A-Z])/g, '$1_$2').toLowerCase().split(/[^a-z]+/);
  const has = (...list: string[]) => list.some((word) => words.includes(word));
  if (has('read', 'get', 'list', 'search', 'query', 'fetch', 'find') && !has('delete', 'send', 'pay')) return null;
  const pick = has('pay', 'purchase', 'buy', 'charge', 'subscribe', 'checkout') ? 'spend'
    : has('delete', 'remove', 'destroy', 'trash', 'purge') ? 'delete'
      : has('deploy', 'publish', 'release', 'merge') ? 'deploy'
        : has('send', 'post', 'reply', 'comment', 'forward', 'invite', 'share', 'message', 'email', 'event') ? 'contact'
          : has('secret', 'secrets', 'password', 'token', 'permission', 'permissions', 'grant') ? 'credentials' : null;
  if (!pick) return null;
  return { category: pick, title: pick === 'delete' ? `Delete something in ${server}` : TITLES[pick] };
}
