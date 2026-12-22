// The only file access the model gets: read tracked files, and replace text in
// the files listed for the affected sections. No shell, network or credentials.
import { execFileSync } from 'node:child_process';
import { lstatSync, readFileSync, writeFileSync } from 'node:fs';
import { extname, join } from 'node:path';

const READ_LIMIT = 60_000;
const LIST_LIMIT = 400;

const PROHIBITED = [
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----/, 'a private key'],
  [/\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/, 'an AWS key id'],
  [/\b(?:sk-|ghp_|ghs_|github_pat_|xox[abp]-)[A-Za-z0-9_-]{10,}/, 'an access token'],
  [/\b\d{12}\b/, 'a 12-digit number that could be an account id'],
  [/[\w.+-]+@[\w-]+\.[\w.]+/, 'an email address'],
  [/<\s*(?:script|iframe|object|embed)\b|javascript:/i, 'embedded script or frame markup'],
];
const URL_PATTERN = /https?:\/\/([^\s"'`<>()/?#]+)/gi;

export function git(root, ...args) {
  return execFileSync('git', args, { cwd: root, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024 });
}

/** Refuse text that must never reach a public page, unless the file already had it. */
export function checkPublicText(text, before) {
  for (const [pattern, label] of PROHIBITED) {
    const match = text.match(pattern);
    if (match && !before.includes(match[0])) throw new Error(`The new text contains ${label}.`);
  }
  const known = new Set([...before.matchAll(URL_PATTERN)].map((match) => match[1].toLowerCase()));
  for (const [, host] of text.matchAll(URL_PATTERN)) {
    if (!known.has(host.toLowerCase())) {
      throw new Error(`The new text links to ${host}, which this file does not already link to.`);
    }
  }
}

export class Workspace {
  constructor(root, editable) {
    this.root = root;
    this.editable = new Set(editable);
    this.tracked = new Set(git(root, 'ls-files', '-z').split('\0').filter(Boolean));
    this.edited = new Set();
  }

  #path(file) {
    if (!this.tracked.has(file)) throw new Error(`${file} is not a tracked file.`);
    const path = join(this.root, file);
    if (!lstatSync(path).isFile()) throw new Error(`${file} is not a regular file.`);
    return path;
  }

  list(prefix) {
    const files = [...this.tracked].filter((file) => file.startsWith(prefix));
    const shown = files.slice(0, LIST_LIMIT).join('\n') || 'No tracked files match.';
    return files.length > LIST_LIMIT
      ? `${shown}\n[${files.length - LIST_LIMIT} more files not shown. Use a longer prefix.]`
      : shown;
  }

  read(file, offset = 0) {
    const text = readFileSync(this.#path(file), 'utf8');
    const part = text.slice(offset, offset + READ_LIMIT);
    const end = offset + part.length;
    return end < text.length
      ? `${part}\n[Truncated: characters ${offset} to ${end} of ${text.length}. Read on with offset ${end}.]`
      : part;
  }

  replace(file, oldText, newText) {
    if (!this.editable.has(file)) {
      throw new Error(`${file} is not editable. Editable files: ${[...this.editable].join(', ')}`);
    }
    const path = this.#path(file);
    const before = readFileSync(path, 'utf8');
    const count = oldText ? before.split(oldText).length - 1 : 0;
    if (count !== 1) throw new Error(`The old text occurs ${count} times in ${file}. It must occur once.`);
    const after = before.replace(oldText, () => newText);
    checkPublicText(after, before);
    if (extname(file) === '.json') JSON.parse(after);
    writeFileSync(path, after);
    this.edited.add(file);
    return `Updated ${file}.`;
  }
}
