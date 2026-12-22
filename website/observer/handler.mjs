import { MAX_WINDOW, observations } from './observations.mjs';

const UTC = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?Z$/;

function reply(statusCode, body) {
  return {
    statusCode,
    headers: { 'content-type': 'application/json', 'cache-control': 'no-store' },
    body: JSON.stringify(body),
  };
}

function window(query) {
  const { start, end, cursor } = query;
  const limit = Number(query.limit ?? 50);
  const length = Date.parse(end) - Date.parse(start);
  const valid = UTC.test(start) && UTC.test(end) && length > 0 && length <= MAX_WINDOW
    && Number.isInteger(limit) && limit >= 1 && limit <= 100;
  return valid ? { start, end, limit, cursor } : null;
}

/** API Gateway HTTP API, payload format 2.0. */
export function createHandler({ store, authorised, clock }) {
  const reader = observations(store, clock);
  return async (event) => {
    try {
      if (!await authorised(event.headers?.authorization)) return reply(401, { detail: 'unauthorised' });
      const query = event.queryStringParameters ?? {};
      if (event.rawPath === '/observations/status') return reply(200, await reader.status());
      let found;
      if (event.rawPath === '/observations/runs') {
        const parsed = window(query);
        if (!parsed) return reply(400, { detail: 'invalid_window' });
        found = await reader.runs(parsed);
      } else {
        const id = /^\/observations\/runs\/([a-f0-9]{64})$/.exec(event.rawPath)?.[1];
        found = id && await reader.run(id);
      }
      return found ? reply(200, found) : reply(404, { detail: 'not_found' });
    } catch (error) {
      console.error(error);
      return reply(503, { detail: 'unavailable' });
    }
  };
}
