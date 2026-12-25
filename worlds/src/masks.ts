// Removes known secrets from anything that leaves this machine.
const PATTERNS = [
  /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)/g,
  /\b(?:sk|pk|rk)[-_](?:live|test|ant|proj|admin)?[-_]?[A-Za-z0-9_-]{20,}/g,
  /\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|glpat-[A-Za-z0-9_-]{20,})/g,
  /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/g,
  /\bxox[abeoprs]-[A-Za-z0-9-]{10,}/g,
  /\bAIza[A-Za-z0-9_-]{35}/g,
  /\bFlyV1\s+[A-Za-z0-9_+/=,-]{20,}/g,
  /\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]+/g,
  /(?<=:\/\/[^\s:/@]{1,80}:)[^\s@/]{4,}(?=@)/g,
];
const ASSIGNED = /((?:api[_-]?key|secret|token|password|passwd|private[_-]?key)["']?\s*[:=]\s*["']?)([^\s"',;]{8,})/gi;
const SECRET_NAME = /(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)/i;
const HIDDEN = '[hidden]';

export function createMask(environment: NodeJS.ProcessEnv = process.env, extra: string[] = []) {
  const known = [...new Set([...extra, ...Object.entries(environment)
    .filter(([name, value]) => SECRET_NAME.test(name) && value && value.length >= 12 && !/[\\/]/.test(value.slice(0, 2)))
    .map(([, value]) => value as string)])].sort((a, b) => b.length - a.length);
  const text = (value: string) => {
    let result = value;
    for (const secret of known) result = result.replaceAll(secret, HIDDEN);
    for (const pattern of PATTERNS) result = result.replace(pattern, HIDDEN);
    return result.replace(ASSIGNED, `$1${HIDDEN}`);
  };
  const deep = <T>(value: T): T => {
    if (typeof value === 'string') return text(value) as T;
    if (Array.isArray(value)) return value.map(deep) as T;
    if (value && typeof value === 'object') {
      return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, deep(item)])) as T;
    }
    return value;
  };
  return { text, deep };
}
export type Mask = ReturnType<typeof createMask>;
