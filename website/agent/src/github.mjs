// Publishes the agent's edits as one standing pull request, signed in as a
// GitHub App. The token is requested only after the model has finished.
import { createSign } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { git } from './workspace.mjs';

export const BRANCH = 'website-agent/updates';
const API = 'https://api.github.com';
const REQUIRED_CHECKS = ['Test', 'Build and check website'];
const CHECK_ATTEMPTS = 40;

const encode = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');

export function appJwt(appId, privateKey, now = Math.floor(Date.now() / 1000)) {
  const body = `${encode({ alg: 'RS256', typ: 'JWT' })}.${encode({ iat: now - 60, exp: now + 540, iss: appId })}`;
  return `${body}.${createSign('RSA-SHA256').update(body).sign(privateKey, 'base64url')}`;
}

export function githubApi(token, fetcher = fetch) {
  return async (method, path, body) => {
    const response = await fetcher(`${API}${path}`, {
      method,
      headers: {
        accept: 'application/vnd.github+json',
        authorization: `Bearer ${token}`,
        'user-agent': 'ai-website-agent',
        'x-github-api-version': '2022-11-28',
      },
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) {
      const { message } = await response.json().catch(() => ({}));
      throw new Error(`GitHub ${method} ${path} returned ${response.status}: ${message ?? 'no detail'}`);
    }
    return response.status === 204 ? null : response.json();
  };
}

export async function installationApi({ appId, privateKey, repository, fetcher }) {
  const app = githubApi(appJwt(appId, privateKey), fetcher);
  const { id } = await app('GET', `/repos/${repository}/installation`);
  const { token } = await app('POST', `/app/installations/${id}/access_tokens`, {
    repositories: [repository.split('/')[1]],
    permissions: { checks: 'read', contents: 'write', pull_requests: 'write' },
  });
  return githubApi(token, fetcher);
}

/**
 * Commit the working tree on top of the base branch and any edits already
 * waiting in the standing pull request, then open or extend that pull request.
 * Branch updates are never forced, so a reviewer's own commits survive.
 */
export async function publish({ api, repository, root, base, baseSha, pendingSha, title, notes }) {
  const repo = `/repos/${repository}`;
  const files = git(root, 'diff', '--no-renames', '--name-only', '-z', baseSha).split('\0').filter(Boolean);
  const { tree: { sha: baseTree } } = await api('GET', `${repo}/git/commits/${baseSha}`);
  const tree = await api('POST', `${repo}/git/trees`, {
    base_tree: baseTree,
    tree: await Promise.all(files.map(async (path) => {
      if (!existsSync(join(root, path))) return { path, mode: '100644', type: 'blob', sha: null };
      const blob = await api('POST', `${repo}/git/blobs`, {
        content: readFileSync(join(root, path)).toString('base64'),
        encoding: 'base64',
      });
      return { path, mode: '100644', type: 'blob', sha: blob.sha };
    })),
  });
  const commit = await api('POST', `${repo}/git/commits`, {
    message: `docs: ${title}`,
    tree: tree.sha,
    parents: pendingSha ? [pendingSha, baseSha] : [baseSha],
  });
  if (pendingSha) {
    await api('PATCH', `${repo}/git/refs/heads/${BRANCH}`, { sha: commit.sha, force: false });
  } else {
    await api('POST', `${repo}/git/refs`, { ref: `refs/heads/${BRANCH}`, sha: commit.sha });
  }

  const owner = repository.split('/')[0];
  const [open] = await api('GET', `${repo}/pulls?state=open&base=${base}&head=${owner}:${BRANCH}`);
  if (open) {
    await api('PATCH', `${repo}/pulls/${open.number}`, { body: `${open.body ?? ''}\n\n${notes}` });
    return { number: open.number, url: open.html_url, sha: commit.sha, files };
  }
  const created = await api('POST', `${repo}/pulls`, {
    title: 'docs: update the AI website to match recent changes',
    head: BRANCH,
    base,
    body: `## What changed\n\nThe AI website agent found website content that recent changes made out of date. `
      + `It merges this pull request when the checks pass.\n\n${notes}`,
  });
  return { number: created.number, url: created.html_url, sha: commit.sha, files };
}

/**
 * Merge once the required checks pass on exactly this commit. The app's
 * branch-protection exemption also skips those checks, so they are enforced
 * here. Returns the reason when a person has to finish instead.
 */
export async function merge({ api, repository, pullRequest, allowed, wait = () => sleep(30_000) }) {
  const repo = `/repos/${repository}`;
  const extra = pullRequest.files.filter((file) => !allowed.has(file));
  if (extra.length) return `The pull request also changes ${extra.join(', ')}.`;

  let waiting = REQUIRED_CHECKS;
  for (let attempt = 0; waiting.length && attempt < CHECK_ATTEMPTS; attempt += 1) {
    await wait();
    const { check_runs: runs } = await api('GET', `${repo}/commits/${pullRequest.sha}/check-runs?per_page=100`);
    const done = runs.filter((run) => run.app?.slug === 'github-actions' && run.status === 'completed');
    const failed = done.find((run) => REQUIRED_CHECKS.includes(run.name) && run.conclusion !== 'success');
    if (failed) return `The check "${failed.name}" did not pass.`;
    waiting = REQUIRED_CHECKS.filter((name) => !done.some((run) => run.name === name));
  }
  if (waiting.length) return `These checks did not finish in time: ${waiting.join(', ')}.`;

  try {
    // GitHub refuses the merge if anyone has pushed since this commit.
    await api('PUT', `${repo}/pulls/${pullRequest.number}/merge`, { sha: pullRequest.sha, merge_method: 'merge' });
  } catch (error) {
    return error.message;
  }
  // The next run starts from development, so a leftover branch is harmless.
  await api('DELETE', `${repo}/git/refs/heads/${BRANCH}`).catch(() => {});
  return null;
}
