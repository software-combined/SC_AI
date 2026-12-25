import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { after, describe, it } from 'node:test';
import { alive } from '../../src/processes.ts';
import { startStack, until, wait } from '../helpers.ts';
import type { Step } from '../scripted-model.ts';

// These run the real Codex App Server and the real Claude Code, with a scripted model behind each.
for (const kind of ['codex', 'claude'] as const) {
  const id = kind === 'codex' ? 'builder' : 'scout';
  const start = async (steps: Step[]) => {
    const stack = await startStack({ [kind]: steps });
    return { stack, model: stack.models[kind]! };
  };
  describe(kind, { concurrency: false }, () => {
    it('works, shows its screen and talks', async () => {
      const { stack, model } = await start([
        { run: 'echo working-on-it' },
        { tool: 'show', input: { title: 'The design', svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 750"/>' } },
        { say: 'The page is ready. Next I will test it.' },
        { say: 'I remember.' },
      ]);
      after(() => stack.close());
      assert.equal((await stack.send({ type: 'send', agentId: id, text: 'Build the page' })).code, 'done');
      await until(() => stack.agent(id).say, 'a spoken line');
      const agent = stack.agent(id);
      assert.equal(agent.status, 'idle', agent.headline);
      assert.equal(agent.terminal?.command, 'echo working-on-it');
      assert.match(agent.terminal!.output, /working-on-it/);
      assert.equal(agent.terminal?.exitCode, 0);
      assert.equal(agent.canvas?.title, 'The design');
      assert.equal(agent.say?.text, 'The page is ready. Next I will test it.');
      assert.ok(agent.messages.some(({ from, text }) => from === 'you' && text === 'Build the page'));
      // The conversation carries on after the connector restarts.
      await stack.restartConnector();
      const before = agent.say!.id;
      await stack.send({ type: 'send', agentId: id, text: 'Do you remember?' });
      await until(() => stack.agent(id).say?.id !== before && stack.agent(id).say, 'the second line');
      assert.match(JSON.stringify(model.requests.at(-1)), /Build the page/);
    });

    it('asks a question and carries on with the answer', async () => {
      const { stack, model } = await start([
        { tool: 'ask', input: { question: 'Which colour?', why: 'It sets the theme.', options: [{ label: 'Teal' }, { label: 'Orange' }] } },
        { say: 'I am waiting for your choice.' }, { say: 'Teal it is.' },
      ]);
      after(() => stack.close());
      await stack.send({ type: 'send', agentId: id, text: 'Pick a theme' });
      const need = await until(() => stack.agent(id).needs[0], 'the question');
      await until(() => stack.agent(id).messages.some(({ text }) => text.includes('waiting for your choice')), 'the turn to end');
      await wait(200);
      assert.equal(stack.agent(id).status, 'waiting');
      assert.equal(need.kind, 'question');
      await stack.send({ type: 'answer', agentId: id, needId: need.id, choice: '1' });
      await until(() => stack.agent(id).say?.text === 'Teal it is.', 'the reply');
      assert.match(JSON.stringify(model.requests.at(-1)), /Which colour\?.{0,8}: Teal/);
      assert.equal(stack.agent(id).needs.length, 0);
    });

    it('pauses a listed action, and a decline stops it', async () => {
      const { stack } = await start([]);
      after(() => stack.close());
      const outside = path.join(stack.folder, 'keep-me');
      fs.writeFileSync(outside, 'important');
      stack.models[kind]!.push({ run: `rm -rf ${outside}` }, { say: 'I left it alone.' });
      await stack.send({ type: 'send', agentId: id, text: 'Tidy up' });
      const need = await until(() => stack.agent(id).needs[0], 'the approval');
      assert.equal(need.category, 'delete');
      assert.match(need.detail, /rm -rf/);
      await wait(300);
      assert.ok(fs.existsSync(outside));
      // Approving needs a fingerprint or face check, which this device does not have.
      assert.equal((await stack.send({ type: 'answer', agentId: id, needId: need.id, choice: 'approve' })).code, 'verify');
      assert.ok(fs.existsSync(outside));
      assert.equal((await stack.send({ type: 'answer', agentId: id, needId: need.id, choice: 'decline' })).code, 'done');
      await until(() => stack.agent(id).status === 'idle', 'the turn to end');
      assert.ok(fs.existsSync(outside));
    });

    it('stops the agent and every program it started', async () => {
      const { stack } = await start([]);
      after(() => stack.close());
      const pidFile = path.join(stack.project, 'pids');
      // Only Linux can also find a program that detached itself. Windows has no sh, and its shells number programs their own way.
      const script = path.join(stack.folder, 'job.cjs').replaceAll('\\', '/');
      fs.writeFileSync(script, `const child = require('node:child_process').spawn(process.execPath, ['-e', 'setTimeout(() => {}, 300000)']);
        require('node:fs').writeFileSync(${JSON.stringify(pidFile)}, process.pid + '\\n' + child.pid);`);
      stack.models[kind]!.push({ run: process.platform === 'linux'
        ? `sh -c 'echo $$ >> ${pidFile}; (setsid sleep 300 & echo $! >> ${pidFile}); exec sleep 300'` : `node ${script}` });
      await stack.send({ type: 'send', agentId: id, text: 'Start the long job' });
      const pids = await until(() => {
        const list = fs.existsSync(pidFile) ? fs.readFileSync(pidFile, 'utf8').trim().split('\n').map(Number) : [];
        return list.length === 2 && list.every(alive) && list;
      }, 'both programs');
      const ack = await stack.send({ type: 'stop', agentId: id });
      assert.equal(ack.code, 'done', ack.message);
      assert.deepEqual(pids.filter(alive), []);
      await until(() => stack.agent(id).status === 'stopped', 'the stopped state');
      assert.match(stack.agent(id).headline, /processes ended/);
      // A new message starts it again.
      stack.models[kind]!.push({ say: 'Back at my desk.' });
      await stack.send({ type: 'send', agentId: id, text: 'Come back' });
      await until(() => stack.agent(id).say?.text === 'Back at my desk.', 'the agent to return');
    });
  });
}

it('checks every Claude Code tool that runs a command or edits a file', async (context) => {
  const { folder, agent, send, models, close } = await startStack({ claude: [] });
  context.after(close);
  const outside = path.join(folder, 'keep-me'), notebook = path.join(folder, '.ssh', 'notes.ipynb');
  fs.writeFileSync(outside, 'important');
  fs.mkdirSync(path.dirname(notebook));
  fs.writeFileSync(notebook, JSON.stringify({ cells: [{ cell_type: 'code', id: 'one', source: '', metadata: {}, outputs: [], execution_count: null }], metadata: {}, nbformat: 4, nbformat_minor: 5 }));
  models.claude!.push({ use: 'Monitor', input: { description: 'Watch', timeout_ms: 5000, command: `rm -rf ${outside}` } },
    { use: 'Read', input: { file_path: notebook } }, { use: 'NotebookEdit', input: { notebook_path: notebook, cell_id: 'one', new_source: 'x' } }, { say: 'I left them alone.' });
  await send({ type: 'send', agentId: 'scout', text: 'Watch this' });
  for (const category of ['delete', 'credentials']) {
    const need = await until(() => agent('scout').needs[0], `the ${category} approval`, 10_000);
    assert.equal(need.category, category);
    assert.equal((await send({ type: 'answer', agentId: 'scout', needId: need.id, choice: 'decline' })).code, 'done');
    await until(() => !agent('scout').needs.some(({ id }) => id === need.id), 'the answer');
  }
  await until(() => agent('scout').status === 'idle', 'the turn to end');
  assert.ok(fs.existsSync(outside));
});

it('loses nothing and repeats nothing when the server drops', async (context) => {
  const stack = await startStack({ codex: [{ hold: 1500, say: 'Finished while you were away.' }, { say: 'And the second job.' }] });
  context.after(() => stack.close());
  const model = stack.models.codex!, { world } = stack.connector;
  await stack.send({ type: 'send', agentId: 'builder', text: 'First job' });
  await until(() => model.requests.length === 1, 'the first request');
  await stack.dropServer();
  await until(() => world.state.agents.builder!.say?.text === 'Finished while you were away.', 'the work to finish offline');
  await stack.resumeServer();
  assert.equal(stack.agent('builder').say?.text, 'Finished while you were away.');
  // A phone that never saw the answer sends the same command again.
  const second = await stack.phone.signed({ type: 'send', agentId: 'builder', text: 'Second job' });
  stack.relay.send(second); stack.relay.send(second);
  await until(() => stack.agent('builder').say?.text === 'And the second job.', 'the second job');
  await stack.restartConnector();
  stack.relay.send(second);
  await until(() => stack.relay.acks.length >= 3, 'the repeated answer');
  await wait(300);
  assert.equal(stack.agent('builder').messages.filter(({ text }) => text === 'Second job').length, 1);
  assert.equal(model.requests.length, 2);
});
