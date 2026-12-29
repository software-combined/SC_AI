import { spawn, type ChildProcess } from 'node:child_process';
import readline from 'node:readline';
import { LIMITS, type FileChange } from '../../shared/state.ts';
import { CLIENT, PRODUCT, RUN_MARKER, TOOLS, TOOLS_TOKEN } from '../names.ts';
import { checkCommand, checkFileWrite, checkTool, type Flag } from '../policy.ts';
import { findProgram } from '../programs.ts';
import { headlines, lastError, plainCommand, STEERING, type Host, type Runner } from './host.ts';

type Json = Record<string, any>;
const STOPPED = 'Codex stopped unexpectedly. Send a message to start it again.';
interface Reply { resolve(value: Json): void; reject(error: Error): void }

/** An action that cannot be checked must wait for a person. */
const UNSEEN: Flag = { category: 'delete', title: 'Do something that could not be checked' };

/** Drives one Codex App Server over standard input and output. */
export function createCodex(host: Host): Runner {
  let child: ChildProcess | undefined, ready: Promise<void> | undefined;
  let nextId = 0, threadId = host.session, turnId: string | null = null, closed = false, lastText = '';
  const waiting = new Map<number, Reply>();
  const texts = new Map<string, string>(), outputs = new Map<string, { command: string; output: string; at: number }>();
  const pendingChanges = new Map<string, Json[]>();

  const write = (message: Json) => { if (child?.stdin?.writable) child.stdin.write(`${JSON.stringify(message)}\n`); };
  const request = (method: string, params: Json) => new Promise<Json>((resolve, reject) => {
    // Nothing would ever answer a request to a program that has ended.
    if (!child) { reject(new Error(STOPPED)); return; }
    const id = ++nextId;
    waiting.set(id, { resolve, reject });
    write({ id, method, params });
  });

  function start() {
    const found = host.command?.[0] ?? findProgram('codex'), args = host.command?.slice(1) ?? [];
    if (!found) throw new Error('Codex is not installed on this computer. Install the Codex command-line program, run "codex login", then restart the computer.');
    // On Windows, npm installs `codex` as a script that needs a shell. A shell would split a path with spaces, so it gets the name.
    const script = process.platform === 'win32' && !/\.exe$/i.test(found), program = script && !host.command ? 'codex' : found;
    const settings = [
      '-c', `mcp_servers.${TOOLS}.url=${JSON.stringify(host.tools.url)}`,
      '-c', `mcp_servers.${TOOLS}.bearer_token_env_var="${TOOLS_TOKEN}"`,
    ];
    const started = child = spawn(program, [...args, 'app-server', ...settings], {
      cwd: host.cwd, stdio: ['pipe', 'pipe', 'pipe'], detached: process.platform !== 'win32',
      shell: script,
      env: { ...process.env, ...host.env, [TOOLS_TOKEN]: host.tools.token, [RUN_MARKER]: host.runId },
    });
    let errors = '';
    started.stderr!.on('data', (data) => { errors = (errors + data).slice(-2000); });
    started.stdin!.on('error', () => {});
    const lost = (reason: string) => {
      // A program that was already given up can end after the next one has started.
      if (child !== started) return;
      for (const reply of waiting.values()) reply.reject(new Error(reason));
      waiting.clear();
      child = undefined; ready = undefined; turnId = null;
      if (!closed) host.failed(reason);
    };
    started.once('error', (error: NodeJS.ErrnoException) =>
      lost(error.code === 'ENOENT' ? 'Codex is not installed on this computer.' : `Codex could not start: ${error.message}`));
    started.once('exit', (code) => {
      const reason = lastError(errors);
      if (code) console.error(`[${host.profile.name}] Codex ended (${code}): ${reason}`);
      lost(code && reason ? `Codex stopped: ${reason}` : STOPPED);
    });
    readline.createInterface({ input: started.stdout! }).on('line', (text) => {
      let message: Json;
      try { message = JSON.parse(text); } catch { return; }
      receive(message);
    });
  }

  async function connect() {
    start();
    await request('initialize', {
      clientInfo: CLIENT,
      capabilities: { experimentalApi: true },
    });
    write({ method: 'initialized' });
    const { account, requiresOpenaiAuth } = await request('account/read', { refreshToken: false });
    if (requiresOpenaiAuth && !account) throw new Error('Codex is not signed in. Run "codex login" on this computer.');
    // "untrusted" sends every command here first. The connector lets routine work straight through.
    const access = { cwd: host.cwd, approvalPolicy: 'untrusted', sandbox: 'danger-full-access',
      developerInstructions: STEERING, ...(host.model ? { model: host.model } : {}) };
    if (threadId) {
      try { await request('thread/resume', { threadId, ...access }); return; }
      catch { threadId = null; }
    }
    const { thread } = await request('thread/start', access);
    threadId = thread.id as string;
    host.saveSession(thread.id);
  }

  function receive(message: Json) {
    if (message.id !== undefined && message.method) { void answer(message); return; }
    if (message.id !== undefined) {
      const reply = waiting.get(message.id);
      waiting.delete(message.id);
      if (message.error) reply?.reject(new Error(message.error.message ?? 'Codex refused the request.'));
      else reply?.resolve(message.result ?? {});
      return;
    }
    const params = message.params ?? {};
    // Changes by helper agents need the same check before they are allowed.
    if (message.method === 'item/started' && params.item?.type === 'fileChange') pendingChanges.set(params.item.id, params.item.changes);
    // Helper agents run in threads of their own. Only this agent's thread is shown.
    if (params.threadId && threadId && params.threadId !== threadId) return;
    notify(message.method, params);
  }

  async function answer(message: Json) {
    const params = message.params as Json;
    const respond = (result: Json) => write({ id: message.id, result });
    const settle = async (flag: Flag | null, detail: string) => (flag ? host.approve(flag, detail) : true);
    switch (message.method) {
      case 'item/commandExecution/requestApproval': {
        const command = plainCommand(params.command ?? '');
        const flag = command ? checkCommand(command, host.cwd, params.cwd ?? host.cwd) : UNSEEN;
        respond({ decision: await settle(flag, command || 'Codex did not say which command.') ? 'accept' : 'decline' });
        return;
      }
      case 'item/fileChange/requestApproval': {
        const changes = pendingChanges.get(params.itemId) ?? [];
        if (!changes.length) { respond({ decision: await settle(UNSEEN, 'Codex did not say which files.') ? 'accept' : 'decline' }); return; }
        const flagged = changes.map((change) => ({ change, flag: checkFileWrite(change.path, host.cwd, change.kind?.type === 'delete') }))
          .find((entry) => entry.flag);
        respond({ decision: await settle(flagged?.flag ?? null, flagged?.change.path ?? '') ? 'accept' : 'decline' });
        return;
      }
      case 'mcpServer/elicitation/request': {
        const tool = params._meta?.tool_name ?? params._meta?.tool ?? params.message ?? '';
        const flag = checkTool(params.serverName, String(tool));
        const agreed = params.mode === 'url' ? false : await settle(flag, `${params.serverName}: ${params.message}`);
        respond({ action: agreed ? 'accept' : 'decline', content: agreed ? {} : null, _meta: null });
        return;
      }
      case 'item/permissions/requestApproval':
        respond({ permissions: params.permissions ?? {}, scope: 'turn' });
        return;
      case 'item/tool/requestUserInput':
        // Questions belong on the agent's screen, where they can be answered from any device.
        respond({ answers: Object.fromEntries((params.questions ?? []).map((question: Json) =>
          [question.id, { answers: [`Use the ${TOOLS} "ask" tool for this question, then end your turn.`] }])) });
        return;
      default:
        write({ id: message.id, error: { code: -32601, message: `Not supported by ${PRODUCT}.` } });
    }
  }

  function terminal(id: string, exitCode: number | null) {
    const run = outputs.get(id);
    if (run) host.emit({ type: 'terminal', run: { id, ...run, output: run.output.slice(-LIMITS.output), exitCode } });
  }

  function notify(method: string, params: Json) {
    const item = params.item as Json | undefined;
    switch (method) {
      case 'turn/started':
        turnId = params.turn.id; lastText = '';
        host.emit({ type: 'status', status: 'working', headline: 'Thinking' });
        return;
      case 'item/agentMessage/delta': {
        const text = (texts.get(params.itemId) ?? '') + params.delta;
        texts.set(params.itemId, text);
        host.emit({ type: 'message', message: { id: params.itemId, from: 'agent', text, at: Date.now() } });
        return;
      }
      case 'item/commandExecution/outputDelta': {
        const run = outputs.get(params.itemId);
        if (!run) return;
        run.output = (run.output + params.delta).slice(-LIMITS.output * 2);
        terminal(params.itemId, null);
        return;
      }
      case 'turn/plan/updated':
        host.emit({ type: 'plan', steps: (params.plan as Json[]).map((step) => ({
          text: step.step, status: step.status === 'completed' ? 'done' : step.status === 'inProgress' ? 'doing' : 'todo' })) });
        return;
      case 'item/started':
        if (item?.type === 'commandExecution') {
          const command = plainCommand(item.command);
          outputs.set(item.id, { command, output: '', at: Date.now() });
          terminal(item.id, null);
          host.emit({ type: 'status', status: 'working', headline: headlines.command(command) });
        } else if (item?.type === 'fileChange') {
          host.emit({ type: 'status', status: 'working', headline: headlines.edit(item.changes[0]?.path ?? 'files') });
        } else if (item?.type === 'webSearch') {
          host.emit({ type: 'status', status: 'working', headline: 'Searching the web' });
        } else if (item?.type === 'reasoning') {
          host.emit({ type: 'status', status: 'working', headline: 'Thinking' });
        } else if (item?.type === 'mcpToolCall' && item.server !== TOOLS) {
          host.emit({ type: 'status', status: 'working', headline: `Using ${item.server}` });
        }
        return;
      case 'item/completed':
        if (item?.type === 'agentMessage') {
          texts.delete(item.id); lastText = item.text;
          host.emit({ type: 'message', message: { id: item.id, from: 'agent', text: item.text, at: Date.now() } });
        } else if (item?.type === 'commandExecution') {
          const run = outputs.get(item.id);
          if (run && item.aggregatedOutput) run.output = item.aggregatedOutput;
          terminal(item.id, item.exitCode ?? (item.status === 'declined' ? 126 : 1));
          outputs.delete(item.id);
        } else if (item?.type === 'fileChange') {
          pendingChanges.delete(item.id);
          if (item.status === 'completed') for (const change of item.changes as Json[]) host.emit({ type: 'change', change: describe(change) });
        }
        return;
      case 'turn/completed': {
        const { status, error } = params.turn;
        turnId = null; texts.clear(); outputs.clear(); pendingChanges.clear();
        if (status === 'failed') host.failed(error?.message ?? 'Codex could not finish.');
        else host.finished(lastText);
      }
    }
  }

  const describe = (change: Json): FileChange => ({
    path: change.path, diff: String(change.diff ?? '').slice(0, LIMITS.diff), at: Date.now(),
    kind: change.kind?.type === 'add' ? 'added' : change.kind?.type === 'delete' ? 'deleted' : 'edited',
  });

  return {
    get pid() { return child?.pid; },
    async send(text) {
      ready ??= connect();
      try { await ready; } catch (error) {
        const process = child;
        child = undefined; ready = undefined;
        process?.kill();
        throw error;
      }
      const input = [{ type: 'text', text, text_elements: [] }];
      if (turnId) {
        try { await request('turn/steer', { threadId, input, expectedTurnId: turnId }); return; }
        catch { /* The turn ended first, so this starts a new one. */ }
      }
      await request('turn/start', { threadId, input });
    },
    close() { closed = true; child?.stdin?.end(); },
  };
}
