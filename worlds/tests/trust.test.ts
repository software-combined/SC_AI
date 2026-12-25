import assert from 'node:assert/strict';
import { it } from 'node:test';
import { randomId } from '../shared/crypto.ts';
import { createStore, serverOrigin } from '../src/store.ts';
import { createTrust } from '../src/trust.ts';
import { pair, startStack, temporaryFolder } from './helpers.ts';

it('pairs once, for ten minutes, with five tries', async () => {
  let time = 1_000_000;
  const trust = createTrust(createStore(temporaryFolder()), 'https://server.example', () => time);
  const attempt = async (link: string) => (await pair(trust, link)).result.ok;
  const first = trust.openPairing();
  assert.equal(await attempt(first), true);
  assert.equal(await attempt(first), false, 'a used link');
  const late = trust.openPairing();
  time += 11 * 60_000;
  assert.equal(await attempt(late), false, 'an old link');
  const guessed = trust.openPairing();
  for (let tries = 0; tries < 5; tries++) assert.equal(await attempt(`https://server.example/#pair=${randomId()}`), false);
  assert.equal(await attempt(guessed), false, 'after five wrong tries');
  assert.equal(trust.known().length, 1);
});

it('needs encryption unless the server is this computer', () => {
  assert.equal(serverOrigin('https://server.example/path'), 'https://server.example');
  assert.equal(serverOrigin('http://localhost:4600'), 'http://localhost:4600');
  for (const address of ['http://server.example', 'http://localhost.example', 'ftp://server.example', 'server.example']) assert.throws(() => serverOrigin(address));
});

it('refuses altered and unknown commands, and runs a repeated one once', async (context) => {
  const stack = await startStack({ codex: [] });
  context.after(() => stack.close());
  const { world, trust, pair: openPairing } = stack.connector;
  const command = await stack.phone.signed({ type: 'stop', agentId: null });
  const run = (change: object) => world.command({ ...command, ...change });
  const other = await pair(trust, openPairing(), 'Other phone');
  assert.equal((await run({ body: command.body.replace('null', '"builder"') })).code, 'refused');
  assert.equal((await run({ signature: (await other.signed({ type: 'stop', agentId: null })).signature })).code, 'refused');
  assert.equal((await run({ deviceId: 'someone-else' })).code, 'refused');
  const first = await run({}), { seq } = world.state;
  assert.equal(first.code, 'done');
  assert.deepEqual(await run({}), first);
  assert.equal(world.state.seq, seq);
  // A removed device loses its access at once.
  assert.equal((await stack.send({ type: 'device.remove', deviceId: other.deviceId })).code, 'done');
  assert.equal((await world.command(await other.signed({ type: 'stop', agentId: null }))).code, 'refused');
});
