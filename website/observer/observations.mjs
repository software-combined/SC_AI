// Turns the website agent's run records into the read-only observation format
// that an agents dashboard reads (sc-agents-observation-v2).
import { createHash } from 'node:crypto';

export const SCOPE = {
  company: 'scg',
  application: 'sc-ai-website',
  environment: 'production',
  job: 'ai_website',
  bot: 'ai-website',
  deployment: 'ai-website-20261221',
};
export const MAX_WINDOW = 31 * 24 * 60 * 60 * 1000;
const MINUTE = 60 * 1000;
const RUN_LIMIT = 45 * MINUTE;
// The agent stops itself at 45 minutes. Later than this, it was stopped from outside.
const LOST_AFTER = 50 * MINUTE;
const RECENT = 15 * MINUTE;
const DAY = 24 * 60 * MINUTE;

export const runId = (key) => createHash('sha256').update(key).digest('hex');

/** `runs/2026-01-02T03-04-05.000Z-abc1234.json` holds the run's start time. */
export function startedAt(key) {
  const time = /^runs\/(\d{4}-\d\d-\d\dT)(\d\d)-(\d\d)-(\d\d\.\d{3}Z)-[0-9a-f]{7}\.json$/.exec(key);
  return time ? Date.parse(`${time[1]}${time[2]}:${time[3]}:${time[4]}`) : NaN;
}

function currentState(record, now) {
  const lost = record.state === 'running' && now - Date.parse(record.startedAt) > LOST_AFTER;
  return lost ? 'failed' : record.state;
}

const source = (status, now) => ({ status, observed_at: new Date(now).toISOString() });

function row(key, record, now) {
  const state = currentState(record, now);
  const openedPullRequest = state === 'merged' || state === 'needs_review';
  const done = state === 'no_change' || openedPullRequest;
  const finishedAt = record.finishedAt ?? null;
  return {
    run_id: runId(key),
    identity: {
      ...SCOPE,
      run_kind: 'business',
      binding: record.commit,
      workflow_version: String(record.version),
      execution_mode: 'model',
      effect_mode: 'live',
      requested_provider: 'amazon-bedrock',
      requested_model: record.model ?? 'not recorded',
      requested_effort: 'medium',
    },
    admitted_at: record.startedAt,
    case: {
      state: { running: 'running', failed: 'held' }[state] ?? 'completed',
      reason_code: state === 'failed' ? 'run_failed' : null,
      deadline: new Date(Date.parse(record.startedAt) + RUN_LIMIT).toISOString(),
    },
    workflow: {
      state: { running: 'PENDING', failed: 'ERROR' }[state] ?? 'SUCCESS',
      created_at: record.startedAt,
      last_dequeued_at: record.startedAt,
      completed_at: finishedAt,
    },
    outcome: { code: done ? state : null, basis: done ? 'recorded_completion' : 'unknown' },
    effect: {
      ledger_state: openedPullRequest ? 'completed' : null,
      // A run that failed or is still going may already have opened a pull request.
      evidence_status: { merged: 'acceptance_recorded', needs_review: 'acceptance_recorded',
        no_change: 'none_recorded' }[state] ?? 'unavailable',
      recorded_count: done ? Number(openedPullRequest) : null,
      confirmed_count: done ? Number(openedPullRequest) : null,
      uncertain_count: done ? 0 : null,
      source: openedPullRequest ? 'website_pull_request' : null,
      effect_mode: 'live',
    },
    attempts: [],
    usage: { status: 'not_recorded', reported_model: null, tokens: null, cost: null, currency: null },
    attention_codes: { failed: ['technical_failure'], needs_review: ['human_review'] }[state] ?? [],
    sources: {
      cases: source('available', now),
      workflows: source('available', now),
      job: source('available', now),
      steps: source('not_applicable', now),
      charges: source('missing', now),
      effects: source(done ? 'available' : 'unavailable', now),
      outcomes: source('available', now),
    },
    // Model spend is billed through Amazon Bedrock and is not in the run record.
    cost: {
      currency: 'AUD', basis: 'recorded_provider_and_gateway', status: 'unknown',
      known_aud: null, reserved_aud: null, requests: null, uncertain_requests: null, charges: [],
    },
    steps: [],
  };
}

/** `store.keys(fromMs, toMs)` lists record keys, oldest first. `store.read(key)` returns one record. */
export function observations(store, clock = Date.now) {
  const envelope = (now) => ({
    contract_version: 'sc-agents-observation-v2', read_only: true, scope: SCOPE, read_at: new Date(now).toISOString(),
  });
  const load = (keys) => Promise.all(keys.map(async (key) => [key, await store.read(key)]));

  const snapshot = (now, filters, rows, nextCursor, completed) => ({
    ...envelope(now),
    filters,
    rows,
    next_cursor: nextCursor,
    totals: {
      known_aud: null, reserved_aud: null, fully_priced_completed: 0,
      completed_cases: completed, average_aud: null, source: source('available', now),
    },
    sources: { cases: source('available', now) },
  });

  return {
    async status() {
      const now = clock();
      const keys = await store.keys(now - DAY, now + MINUTE);
      const recent = await load(keys);
      const latest = recent.at(-1)?.[1] ?? await store.read('latest.json');
      const failures = recent.filter(([, record]) => currentState(record, now) === 'failed').reverse();
      const failedAt = (record) => Date.parse(record.finishedAt ?? record.startedAt);
      return {
        ...envelope(now),
        process: {
          status: 'alive',
          // Nothing runs between merges, so readiness is how the last run ended.
          ready: latest ? currentState(latest, now) !== 'failed' : null,
          observed_at: new Date(now).toISOString(),
        },
        subscription: {
          mailbox: null, active: null, expires_at: null, recovered_through: null,
          recovery_until: null, source: source('not_applicable', now),
        },
        allowance: {
          currency: 'AUD', limit_aud: null, known_aud: null, reserved_aud: null, remaining_aud: null,
          remaining_percent: null, requests: null, uncertain_requests: null, usd_to_aud: null,
          source: source('not_applicable', now),
        },
        operations: {
          // GitHub Actions holds waiting runs, so this service cannot count them.
          queued: null,
          running: recent.filter(([, record]) => currentState(record, now) === 'running').length,
          recent_failures: failures.filter(([, record]) => now - failedAt(record) <= RECENT).length,
          oldest_queued_at: null,
          failures: failures.slice(0, 100).map(([key, record]) => ({
            run_id: runId(key),
            workflow_name: 'ai_website_agent',
            state: 'ERROR',
            created_at: record.startedAt,
            updated_at: record.finishedAt ?? record.startedAt,
          })),
          source: source('available', now),
        },
        sources: { runs: source('available', now) },
      };
    },

    /** Newest first. The cursor is the last key of the previous page. */
    async runs({ start, end, limit, cursor }) {
      const now = clock();
      const keys = await store.keys(Date.parse(start), Date.parse(end));
      const records = (await load(keys)).reverse();
      const from = cursor ? records.findIndex(([key]) => key === cursor) + 1 : 0;
      if (cursor && !from) return null;
      const page = records.slice(from, from + limit);
      return snapshot(
        now,
        { start, end, kind: 'business', legacy: false },
        page.map(([key, record]) => row(key, record, now)),
        from + limit < records.length ? page.at(-1)[0] : null,
        records.filter(([, record]) => !['running', 'failed'].includes(currentState(record, now))).length,
      );
    },

    async run(id) {
      const now = clock();
      const key = (await store.keys(0, now + MINUTE)).find((item) => runId(item) === id);
      if (!key) return null;
      const item = row(key, await store.read(key), now);
      return snapshot(now, null, [item], null, Number(item.case.state === 'completed'));
    },
  };
}
