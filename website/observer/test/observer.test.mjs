import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createHandler } from '../handler.mjs';
import { runId, startedAt } from '../observations.mjs';

const NOW = Date.parse('2026-01-10T12:00:00.000Z');
const TOKEN = 'Bearer fictional';

function record(started, state, extra = {}) {
  return {
    version: 1, agent: 'ai-website-agent', startedAt: started, commit: 'a'.repeat(40), model: 'model-1', state,
    ...(state === 'running' ? {} : { finishedAt: new Date(Date.parse(started) + 60_000).toISOString() }), ...extra,
  };
}
const keyFor = ({ startedAt: time }) => `runs/${time.replaceAll(':', '-')}-aaaaaaa.json`;

function call(records, path, query, authorization = TOKEN) {
  const files = new Map(records.map((item) => [keyFor(item), item]));
  if (records.length) files.set('latest.json', records.at(-1));
  const store = {
    keys: async (from, to) => [...files.keys()].filter((key) => startedAt(key) >= from && startedAt(key) < to),
    read: async (key) => files.get(key) ?? null,
  };
  const handler = createHandler({ store, clock: () => NOW, authorised: async (header) => header === TOKEN });
  return handler({ rawPath: path, queryStringParameters: query, headers: { authorization } })
    .then(({ statusCode, body }) => ({ status: statusCode, body: JSON.parse(body) }));
}
const DAY = { start: '2026-01-10T00:00:00.000Z', end: '2026-01-11T00:00:00.000Z', limit: '100' };

test('a request without the token reads nothing', async () => {
  for (const header of [undefined, '', 'Bearer other']) {
    const { status, body } = await call([record('2026-01-10T11:00:00.000Z', 'merged')], '/observations/status', {}, header ?? null);
    assert.equal(status, 401);
    assert.deepEqual(body, { detail: 'unauthorised' });
  }
});

test('each run state maps to its own result, action evidence and attention', async () => {
  const records = ['no_change', 'merged', 'needs_review', 'failed', 'running']
    .map((state, index) => record(`2026-01-10T11:3${index}:00.000Z`, state, { summary: 'private text', reason: 'private text' }));
  const { status, body } = await call(records, '/observations/runs', DAY);
  assert.equal(status, 200);
  assert.deepEqual(body.rows.map((row) => [
    row.outcome.code, row.case.state, row.workflow.state, row.effect.evidence_status, row.attention_codes,
  ]), [
    [null, 'running', 'PENDING', 'unavailable', []],
    [null, 'held', 'ERROR', 'unavailable', ['technical_failure']],
    ['needs_review', 'completed', 'SUCCESS', 'acceptance_recorded', ['human_review']],
    ['merged', 'completed', 'SUCCESS', 'acceptance_recorded', []],
    ['no_change', 'completed', 'SUCCESS', 'none_recorded', []],
  ]);
  assert.equal(body.totals.completed_cases, 3);
  assert.doesNotMatch(JSON.stringify(body), /private text/);
});

test('a run stopped from outside shows as failed, not running for ever', async () => {
  const records = [record('2026-01-10T11:05:00.000Z', 'running')];
  const { body } = await call(records, '/observations/runs', DAY);
  assert.equal(body.rows[0].workflow.state, 'ERROR');
  assert.equal((await call(records, '/observations/status')).body.process.ready, false);
});

test('pages join without a gap or a repeat, and the window excludes its end', async () => {
  const records = Array.from({ length: 5 }, (_, index) => record(`2026-01-10T0${index}:00:00.000Z`, 'no_change'));
  records.push(record(DAY.end, 'no_change'));
  const seen = [];
  let cursor;
  do {
    const { body } = await call(records, '/observations/runs', { ...DAY, limit: '2', ...(cursor && { cursor }) });
    seen.push(...body.rows.map((row) => row.admitted_at));
    assert.equal(body.totals.completed_cases, 5);
    cursor = body.next_cursor;
  } while (cursor);
  assert.deepEqual(seen, records.slice(0, 5).map((item) => item.startedAt).reverse());
});

test('one run opens by its reference', async () => {
  const item = record('2026-01-09T11:00:00.000Z', 'merged');
  const found = await call([item], `/observations/runs/${runId(keyFor(item))}`);
  assert.equal(found.body.rows[0].run_id, runId(keyFor(item)));
  assert.equal(found.body.filters, null);
  assert.equal((await call([item], `/observations/runs/${'0'.repeat(64)}`)).status, 404);
  assert.equal((await call([item], '/observations/other')).status, 404);
});

test('health follows the last run and stays unknown before the first', async () => {
  const failed = record('2026-01-10T11:50:00.000Z', 'failed');
  const status = async (records) => (await call(records, '/observations/status')).body;
  assert.equal((await status([])).process.ready, null);
  const broken = await status([failed]);
  assert.equal(broken.process.ready, false);
  assert.equal(broken.operations.recent_failures, 1);
  assert.equal((await status([failed, record('2026-01-10T11:55:00.000Z', 'merged')])).process.ready, true);
  // Quiet days still report the last result.
  assert.equal((await status([record('2026-01-02T11:50:00.000Z', 'failed')])).process.ready, false);
});

test('invalid windows are refused', async () => {
  for (const change of [{ limit: '0' }, { limit: '101' }, { start: DAY.end }, { start: 'yesterday' },
    { start: '2025-12-01T00:00:00.000Z' }]) {
    assert.equal((await call([], '/observations/runs', { ...DAY, ...change })).status, 400);
  }
});
