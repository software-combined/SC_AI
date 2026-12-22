// Which website sections does a code change affect? CI runs this file before it
// starts a container, so it uses Node's standard library only.
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const MAP = 'website/source-map.json';

export const covers = (source, file) => file === source || file.startsWith(`${source}/`);

export function loadMap(root = '.') {
  return JSON.parse(readFileSync(`${root}/${MAP}`, 'utf8'));
}

export function affectedSections(map, files) {
  return map.sections
    .map((section) => ({
      ...section,
      changed: files.filter((file) => section.sources.some((source) => covers(source, file))),
    }))
    .filter((section) => section.changed.length > 0);
}

export function changedFiles(base, head, root = '.') {
  return execFileSync('git', ['diff', '--no-renames', '--name-only', '-z', base, head], {
    cwd: root,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  }).split('\0').filter(Boolean);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [base, head] = process.argv.slice(2);
  const files = changedFiles(base, head);
  const sections = affectedSections(loadMap(), files).map((section) => section.id);
  const image = files.some((file) => covers('website/agent', file));
  // GITHUB_OUTPUT format.
  console.log(`affected=${sections.length > 0}`);
  console.log(`image=${image}`);
  console.log(`sections=${sections.join(',')}`);
}
