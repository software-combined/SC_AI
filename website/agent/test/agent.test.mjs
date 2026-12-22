import assert from 'node:assert/strict';
import { generateKeyPairSync } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { BRANCH, githubApi, merge } from '../src/github.mjs';
import { recorder, run, settings } from '../src/main.mjs';
import { bedrockClient, buildRequest } from '../src/model.mjs';
import { affectedSections, loadMap } from '../src/scope.mjs';
import { git, Workspace } from '../src/workspace.mjs';

const CONTENT = 'website/src/content/router.json';
const MAP = {
  sections: [{ id: 'router', about: 'The router', files: [CONTENT], sources: ['router/ai_router'] }],
};
const { privateKey } = generateKeyPairSync('rsa', {
  modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
  publicKeyEncoding: { type: 'spki', format: 'pem' },
});

function commit(root, files, message = 'change') {
  for (const [file, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), text);
  }
  git(root, 'add', '-A');
  git(root, '-c', 'user.name=t', '-c', 'user.email=t@localhost', 'commit', '-qm', message);
  return git(root, 'rev-parse', 'HEAD').trim();
}

function repository() {
  const root = mkdtempSync(join(tmpdir(), 'agent-test-'));
  git(root, 'init', '-q', '-b', 'development');
  const from = commit(root, {
    'website/source-map.json': JSON.stringify(MAP),
    [CONTENT]: '{"title": "Four providers"}\n',
    'router/ai_router/providers.py': 'COUNT = 4\n',
    'README.md': 'readme\n',
  });
  return { root, from };
}

/** Answer Bedrock calls with the given tool calls, one turn each, then stop. */
function modelClient(turns) {
  const requests = [];
  const client = bedrockClient({
    awsRegion: 'ap-southeast-2',
    skipAuth: true,
    fetch: async (url, init) => {
      requests.push({ url: String(url), body: JSON.parse(init.body) });
      const call = turns.shift();
      return Response.json({
        id: 'msg_1', type: 'message', role: 'assistant', model: 'test',
        content: call
          ? [{ type: 'tool_use', id: `toolu_${turns.length}`, name: call[0], input: call[1] }]
          : [{ type: 'text', text: 'Done.' }],
        stop_reason: call ? 'tool_use' : 'end_turn', stop_sequence: null,
        usage: { input_tokens: 1, output_tokens: 1 },
      });
    },
  });
  return { client, requests };
}

const passing = ['Test', 'Build and check website'].map((name) => ({
  name, status: 'completed', conclusion: 'success', app: { slug: 'github-actions' },
}));

function github(openPullRequest, checks = [passing]) {
  const calls = [];
  const fetcher = async (url, { method, body }) => {
    const path = url.replace('https://api.github.com', '');
    calls.push({ method, path, body: body && JSON.parse(body) });
    if (path.endsWith('/installation')) return Response.json({ id: 7 });
    if (path.endsWith('/access_tokens')) return Response.json({ token: 'test' });
    if (method === 'GET' && path.includes('/git/commits/')) return Response.json({ tree: { sha: 'basetree' } });
    if (method === 'GET' && path.includes('/pulls?')) return Response.json(openPullRequest ? [openPullRequest] : []);
    if (path.includes('/check-runs')) return Response.json({ check_runs: checks.length > 1 ? checks.shift() : checks[0] });
    return Response.json({ number: 1, sha: `sha${calls.length}`, html_url: 'https://github.com/o/r/pull/1' });
  };
  return { calls, fetcher };
}

const config = (from, to) => ({
  REPOSITORY: 'o/r', BASE_BRANCH: 'development', FROM_SHA: from, TO_SHA: to, MODEL: 'test-model',
  RECORDS_BUCKET: 'records', GITHUB_APP_ID: '1', GITHUB_APP_KEY: privateKey,
});
const wait = async () => {};
const decide = ['record_decision', { summary: 'Updated the count.', reasons: 'There are five providers.' }];

test('the source map covers every website section with files that exist', () => {
  const root = join(import.meta.dirname, '../../..');
  const { sections } = loadMap(root);
  const pageParts = ['meta', 'nav', 'navAction', 'footer'];
  const site = JSON.parse(readFileSync(join(root, 'website/src/content/site.json'), 'utf8'));
  assert.deepEqual(
    sections.map((section) => section.id).sort(),
    Object.keys(site).filter((key) => !pageParts.includes(key)).sort(),
  );
  const paths = sections.flatMap((section) => [...section.files, ...section.sources]);
  assert.deepEqual(paths.filter((path) => !existsSync(join(root, path))), []);
});

test('a source matches its own path and files below it only', () => {
  const match = (file) => affectedSections(MAP, [file]).length;
  assert.equal(match('router/ai_router/providers.py'), 1);
  assert.equal(match('router/ai_router_old/providers.py'), 0);
  assert.equal(match('router/tests/test_providers.py'), 0);
});

test('a change that makes the website wrong is edited and merged once checks pass', async () => {
  const { root, from } = repository();
  const to = commit(root, { 'router/ai_router/providers.py': 'COUNT = 5\n' });
  const { client, requests } = modelClient([
    ['read_file', { path: CONTENT }],
    ['replace_text', { path: CONTENT, old_text: 'Four', new_text: 'Five' }],
    decide,
  ]);
  const { calls, fetcher } = github(null, [[], passing.slice(0, 1), passing]);
  const result = await run({ config: config(from, to), remote: root, client, fetcher, wait });

  assert.deepEqual(result, {
    state: 'merged', sections: ['router'], summary: 'Updated the count.',
    pullRequest: 'https://github.com/o/r/pull/1',
  });
  assert.match(requests[0].url, /test-model/);
  assert.match(requests[0].body.messages[0].content, /\+COUNT = 5/);
  const blobs = calls.filter(({ path }) => path.endsWith('/git/blobs'));
  assert.equal(blobs.length, 1);
  assert.equal(Buffer.from(blobs[0].body.content, 'base64').toString(), '{"title": "Five providers"}\n');
  assert.deepEqual(calls.find(({ path }) => path.endsWith('/git/commits')).body.parents, [to]);
  assert.equal(calls.find(({ method, path }) => method === 'POST' && path.endsWith('/pulls')).body.base, 'development');
  assert.equal(calls.filter(({ path }) => path.includes('/check-runs')).length, 3);
  const merged = calls.find(({ path }) => path.endsWith('/pulls/1/merge'));
  const [, checked] = calls.find(({ path }) => path.includes('/check-runs')).path.match(/commits\/(\w+)\//);
  assert.equal(merged.body.sha, checked);
});

test('a failed or missing check leaves the pull request for a person', async () => {
  const failed = [passing[0], { ...passing[1], conclusion: 'failure' }];
  const otherApp = [passing[0], { ...passing[1], app: { slug: 'someone-else' } }];
  for (const [checks, reason] of [[failed, /did not pass/], [otherApp, /did not finish/]]) {
    const { calls, fetcher } = github(null, [checks]);
    const api = githubApi('test', fetcher);
    const pullRequest = { number: 1, sha: 'abc', files: [CONTENT] };
    assert.match(await merge({ api, repository: 'o/r', pullRequest, allowed: new Set([CONTENT]), wait }), reason);
    assert.ok(!calls.some(({ path }) => path.endsWith('/merge')));
  }
});

test('a change that needs no edit never signs in to GitHub', async () => {
  const { root, from } = repository();
  const to = commit(root, { 'router/ai_router/providers.py': 'COUNT = 4  # tidy\n' });
  const { calls, fetcher } = github();
  const { client } = modelClient([decide]);
  const result = await run({ config: config(from, to), remote: root, client, fetcher });
  assert.equal(result.state, 'no_change');
  assert.equal(calls.length, 0);
});

test('waiting edits and a reviewer commit are kept, and the branch is not forced', async () => {
  const { root, from } = repository();
  git(root, 'checkout', '-q', '-b', BRANCH);
  const pending = commit(root, { 'website/notes.txt': 'reviewer edit\n' });
  git(root, 'checkout', '-q', 'development');
  const to = commit(root, { 'router/ai_router/providers.py': 'COUNT = 5\n' });
  const { client } = modelClient([['replace_text', { path: CONTENT, old_text: 'Four', new_text: 'Five' }], decide]);
  const { calls, fetcher } = github({ number: 3, body: 'Earlier notes', html_url: 'https://github.com/o/r/pull/3' });
  const result = await run({ config: config(from, to), remote: root, client, fetcher, wait });

  const tree = calls.find(({ path }) => path.endsWith('/git/trees')).body.tree.map(({ path }) => path);
  assert.deepEqual(tree.sort(), ['website/notes.txt', CONTENT].sort());
  assert.deepEqual(calls.find(({ path }) => path.endsWith('/git/commits')).body.parents, [pending, to]);
  assert.equal(calls.find(({ path }) => path.endsWith(BRANCH)).body.force, false);
  assert.match(calls.at(-1).body.body, /^Earlier notes\n\n/);
  assert.equal(result.state, 'needs_review');
  assert.match(result.reason, /website\/notes\.txt/);
});

test('edits without a recorded decision fail and are not published', async () => {
  const { root, from } = repository();
  const to = commit(root, { 'router/ai_router/providers.py': 'COUNT = 5\n' });
  const { client } = modelClient([['replace_text', { path: CONTENT, old_text: 'Four', new_text: 'Five' }]]);
  const { calls, fetcher } = github();
  await assert.rejects(run({ config: config(from, to), remote: root, client, fetcher }), /without a decision/);
  assert.equal(calls.length, 0);
});

test('the model can change only listed files, and only to publishable text', () => {
  const { root } = repository();
  const workspace = new Workspace(root, [CONTENT]);
  assert.throws(() => workspace.replace('README.md', 'readme', 'x'), /not editable/);
  assert.throws(() => workspace.read('../outside'), /not a tracked file/);
  assert.throws(() => workspace.read('.git/config'), /not a tracked file/);
  assert.throws(() => workspace.replace(CONTENT, 'Missing', 'x'), /occurs 0 times/);
  assert.throws(() => workspace.replace(CONTENT, '"Four', 'Four'), SyntaxError);
  for (const [text, reason] of [
    ['<script src=x>', /script/], ['see https://example.net/a', /example\.net/],
    ['call 123456789012', /account id/], ['ask someone@example.com', /email/],
  ]) assert.throws(() => workspace.replace(CONTENT, 'Four', text), reason);
  assert.equal(readFileSync(join(root, CONTENT), 'utf8'), '{"title": "Four providers"}\n');
});

test('a tracked link cannot reach outside the checkout', () => {
  const { root } = repository();
  symlinkSync('/etc/hostname', join(root, 'link'));
  git(root, 'add', '-A');
  assert.throws(() => new Workspace(root, ['link']).read('link'), /not a regular file/);
});

test('oversized diffs are named instead of silently dropped', () => {
  const section = { ...MAP.sections[0], changed: ['router/ai_router/a.py', 'router/ai_router/b.py'] };
  const text = buildRequest([section], (file) => (file.endsWith('a.py') ? 'x'.repeat(300_000) : 'small diff'));
  assert.match(text, /not shown[\s\S]*router\/ai_router\/a\.py/);
  assert.match(text, /small diff/);
});

test('settings refuse a value git could read as an option', () => {
  assert.throws(() => settings({ ...config('--output=x', 'a'.repeat(40)) }), /FROM_SHA/);
});

test('each update replaces the run record and the latest record', async () => {
  const sent = [];
  const save = recorder({ send: async ({ input }) => sent.push(input) }, 'records', {
    startedAt: '2026-01-02T03:04:05.000Z', commit: 'a'.repeat(40),
  });
  await save({ state: 'running' });
  assert.deepEqual(sent.map(({ Key }) => Key), ['runs/2026-01-02T03-04-05.000Z-aaaaaaa.json', 'latest.json']);
  assert.equal(JSON.parse(sent[1].Body).state, 'running');
});
