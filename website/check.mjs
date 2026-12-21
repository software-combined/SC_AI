// Builds the site and checks the output. Run with `npm run check`.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { buildSite } from './build.mjs';

const SECTIONS = ['hero', 'router', 'controls', 'router-app', 'outcomes', 'codebase', 'skills', 'download', 'rollout', 'limits'];
const dist = path.join(path.dirname(fileURLToPath(import.meta.url)), 'dist');
const problems = [];

const site = await buildSite();
for (const key of [...SECTIONS, 'meta', 'nav', 'footer']) {
  if (!site[key]) problems.push(`site.json has no "${key}" section`);
}

const raw = await readFile(path.join(dist, '..', 'src/content/site.json'), 'utf8');
if (raw.includes('\u2014')) problems.push('site.json contains an em dash; house style avoids them');

const domains = new Set(site.skills.domains.map((d) => d.id));
for (const skill of site.skills.items) {
  if (!domains.has(skill.domain)) problems.push(`skill "${skill.name}" has unknown domain "${skill.domain}"`);
}
const stages = new Set(site.codebase.stages.map((s) => s.id));
for (const mode of site.codebase.modes) {
  if (mode.order.length !== stages.size || !mode.order.every((id) => stages.has(id))) {
    problems.push(`codebase mode "${mode.id}" must order every stage exactly once`);
  }
}
const sources = new Set(site.router.explorer.sources.map((s) => s.id));
for (const result of site.router.explorer.results) {
  if (!sources.has(result.source)) problems.push(`route result has unknown source "${result.source}"`);
  if (!site.router.scene.nodes[result.provider]) problems.push(`route result has unknown provider "${result.provider}"`);
}

for (const page of ['index.html', '404.html']) {
  const html = await readFile(path.join(dist, page), 'utf8');
  if (page === 'index.html') {
    for (const id of SECTIONS) {
      if (!html.includes(`data-section="${id}"`)) problems.push(`${page} is missing section "${id}"`);
    }
  }
  // The page must run under a strict content security policy.
  if (/<script(?![^>]*\bsrc=)/.test(html)) problems.push(`${page} has an inline script`);
  if (/<style|\sstyle="/.test(html)) problems.push(`${page} has inline styles`);
  if (/\s(?:src|srcset)="(?:https?:)?\/\//.test(html) || /<link[^>]+rel="(?:stylesheet|preload)"[^>]+href="(?:https?:)?\/\//.test(html)) {
    problems.push(`${page} loads an asset from another host`);
  }
  if (/\{\w+\}/.test(html)) problems.push(`${page} has an unfilled {token}`);
}

if (problems.length) {
  console.error(problems.map((p) => `- ${p}`).join('\n'));
  process.exit(1);
}
console.log(`Website check passed: ${SECTIONS.length} sections, ${site.skills.items.length} skills.`);
