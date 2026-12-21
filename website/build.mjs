// Builds the static site into dist/. Run with `npm run build`.
import { cp, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { build } from 'esbuild';
import { renderIndex, renderNotFound } from './src/render.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '..');
const dist = path.join(here, 'dist');

async function countSkills(dir) {
  let total = 0;
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) total += await countSkills(path.join(dir, entry.name));
    else if (entry.name === 'SKILL.md') total += 1;
  }
  return total;
}

// Figures the copy quotes come from the repository, so they cannot go stale.
export async function repoFacts() {
  const models = JSON.parse(await readFile(path.join(repo, 'router/ai_router/models.json'), 'utf8'));
  const external = models.filter((m) => m.provider === 'openrouter' && m.slug);
  const vendors = new Set(external.map((m) => m.vendor).filter((v) => v && v !== 'OpenRouter'));
  const skills = await countSkills(path.join(repo, 'plugins')) + await countSkills(path.join(repo, 'skills'));
  const routerVersion = (await readFile(path.join(repo, 'router/packaging/VERSION'), 'utf8')).trim();
  // Review depends on Ponytail, so Ponytail is always installed first.
  const marketplace = JSON.parse(await readFile(path.join(repo, '.agents/plugins/marketplace.json'), 'utf8'));
  const names = marketplace.plugins.map((p) => p.name);
  const pluginList = ['scg-ponytail', ...names.filter((n) => n !== 'scg-ponytail')].join(', ');
  return { modelCount: external.length, vendorCount: vendors.size, skillCount: skills, routerVersion, pluginList };
}

export async function loadSite() {
  const facts = await repoFacts();
  const raw = await readFile(path.join(here, 'src/content/site.json'), 'utf8');
  const filled = raw.replace(/\{(\w+)\}/g, (token, key) => {
    if (!(key in facts)) throw new Error(`Unknown token ${token} in site.json`);
    return String(facts[key]);
  });
  return JSON.parse(filled);
}

export async function buildSite() {
  const site = await loadSite();
  await rm(dist, { recursive: true, force: true });
  await mkdir(path.join(dist, 'assets'), { recursive: true });
  await cp(path.join(here, 'src/assets'), path.join(dist, 'assets'), { recursive: true });
  await build({
    entryPoints: [path.join(here, 'src/main.js'), path.join(here, 'src/styles.css')],
    outdir: path.join(dist, 'assets'),
    bundle: true,
    splitting: true,
    format: 'esm',
    minify: true,
    target: 'es2022',
    external: ['*.woff2', '*.png', '*.svg'],
    legalComments: 'eof',
    logLevel: 'warning',
  });
  await writeFile(path.join(dist, 'index.html'), renderIndex(site));
  await writeFile(path.join(dist, '404.html'), renderNotFound(site));
  return site;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  await buildSite();
  console.log('Built website/dist');
}
