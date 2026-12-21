// Publishes the agent's edits as one standing pull request, signed in as a
// GitHub App. The token is requested only after the model has finished.
import { createSign } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { git } from './workspace.mjs';

export const BRANCH = 'website-agent/updates';
const API = 'https://api.github.com';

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
    permissions: { contents: 'write', pull_requests: 'write' },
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
    return open.html_url;
  }
  const created = await api('POST', `${repo}/pulls`, {
    title: 'docs: update the AI website to match recent changes',
    head: BRANCH,
    base,
    body: `## What changed\n\nThe AI website agent found website content that recent changes made out of date. `
      + `Check each statement against its source before you merge.\n\n${notes}`,
  });
  return created.html_url;
}
