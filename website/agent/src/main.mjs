// One run: compare two commits, update the website if they made it wrong, open
// a pull request, merge it when its checks pass, and record the result.
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PutObjectCommand, S3Client } from '@aws-sdk/client-s3';
import { BRANCH, installationApi, merge, publish } from './github.mjs';
import { bedrockClient, review } from './model.mjs';
import { affectedSections, changedFiles, loadMap } from './scope.mjs';
import { git, Workspace } from './workspace.mjs';

const TIME_LIMIT = 45 * 60 * 1000;

const SHA = /^[0-9a-f]{40}$/;

export function settings(env) {
  const names = ['REPOSITORY', 'BASE_BRANCH', 'FROM_SHA', 'TO_SHA', 'MODEL', 'RECORDS_BUCKET',
    'GITHUB_APP_ID', 'GITHUB_APP_KEY'];
  const missing = names.filter((name) => !env[name]);
  if (missing.length) throw new Error(`Missing settings: ${missing.join(', ')}`);
  for (const name of ['FROM_SHA', 'TO_SHA']) {
    if (!SHA.test(env[name])) throw new Error(`${name} must be a full commit id.`);
  }
  return Object.fromEntries(names.map((name) => [name, env[name]]));
}

/** Clone the base branch and add any edits already waiting for review. */
export function checkout(remote, base) {
  const root = mkdtempSync(join(tmpdir(), 'website-'));
  git('.', 'clone', '--quiet', '--branch', base, remote, root);
  const baseSha = git(root, 'rev-parse', 'HEAD').trim();
  let pendingSha;
  if (git(root, 'ls-remote', '--heads', 'origin', BRANCH)) {
    pendingSha = git(root, 'rev-parse', `origin/${BRANCH}`).trim();
    const identity = ['-c', 'user.name=ai-website-agent', '-c', 'user.email=ai-website-agent@localhost'];
    try {
      git(root, ...identity, 'merge', '--quiet', '--no-edit', pendingSha);
    } catch {
      throw new Error(`${BRANCH} conflicts with ${base}. Merge or close its pull request, then run again.`);
    }
  }
  return { root, baseSha, pendingSha };
}

export async function run({ config, remote, client, fetcher, wait }) {
  const { root, baseSha, pendingSha } = checkout(remote, config.BASE_BRANCH);
  const map = loadMap(root);
  const sections = affectedSections(map, changedFiles(config.FROM_SHA, config.TO_SHA, root));
  if (!sections.length) return { state: 'no_change', summary: 'No website section describes the changed files.' };

  const workspace = new Workspace(root, sections.flatMap((section) => section.files));
  const decision = await review({
    client,
    model: config.MODEL,
    workspace,
    sections,
    diffFor: (file) => git(root, 'diff', '--no-renames', config.FROM_SHA, config.TO_SHA, '--', file),
  });
  const result = { sections: sections.map((section) => section.id), summary: decision.summary };
  if (!git(root, 'status', '--porcelain')) return { state: 'no_change', ...result };

  const api = await installationApi({
    appId: config.GITHUB_APP_ID,
    privateKey: config.GITHUB_APP_KEY,
    repository: config.REPOSITORY,
    fetcher,
  });
  const range = `${config.FROM_SHA.slice(0, 7)}...${config.TO_SHA.slice(0, 7)}`;
  const pullRequest = await publish({
    api,
    repository: config.REPOSITORY,
    root,
    base: config.BASE_BRANCH,
    baseSha,
    pendingSha,
    title: `update the AI website for ${config.TO_SHA.slice(0, 7)}`,
    notes: `### [${range}](https://github.com/${config.REPOSITORY}/compare/${config.FROM_SHA}...${config.TO_SHA})\n\n${decision.reasons}`,
  });
  const allowed = new Set(map.sections.flatMap((section) => section.files));
  const blocked = await merge({ api, repository: config.REPOSITORY, pullRequest, allowed, wait });
  return blocked
    ? { state: 'needs_review', ...result, pullRequest: pullRequest.url, reason: blocked }
    : { state: 'merged', ...result, pullRequest: pullRequest.url };
}

export function recorder(s3, bucket, details) {
  const key = `runs/${details.startedAt.replaceAll(':', '-')}-${details.commit.slice(0, 7)}.json`;
  return async (update) => {
    const body = JSON.stringify({ version: 1, agent: 'ai-website-agent', ...details, ...update });
    for (const Key of [key, 'latest.json']) {
      await s3.send(new PutObjectCommand({ Bucket: bucket, Key, Body: body, ContentType: 'application/json' }));
    }
  };
}

if (import.meta.main) {
  const config = settings(process.env);
  // The key must not reach git or any other child process.
  delete process.env.GITHUB_APP_KEY;
  const save = recorder(new S3Client({}), config.RECORDS_BUCKET, {
    startedAt: new Date().toISOString(),
    commit: config.TO_SHA,
    model: config.MODEL,
  });
  await save({ state: 'running' });
  const timeout = new Promise((_, reject) => {
    setTimeout(() => reject(new Error('The run passed its time limit.')), TIME_LIMIT).unref();
  });
  let result;
  try {
    const remote = `https://github.com/${config.REPOSITORY}.git`;
    result = await Promise.race([run({ config, remote, client: bedrockClient() }), timeout]);
  } catch (error) {
    result = { state: 'failed', summary: error.message };
  }
  await save({ ...result, finishedAt: new Date().toISOString() });
  console.log(JSON.stringify(result));
  process.exit(result.state === 'failed' ? 1 : 0);
}
