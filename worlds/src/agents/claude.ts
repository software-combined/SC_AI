import { spawn, type ChildProcess } from 'node:child_process';
import { query, type HookCallback, type Query, type SDKMessage, type SDKUserMessage } from '@anthropic-ai/claude-agent-sdk';
import { LIMITS, type PlanStep } from '../../shared/state.ts';
import { checkCommand, checkFileWrite, checkTool, type Flag } from '../policy.ts';
import { RUN_MARKER, TOOLS } from '../names.ts';
import { findProgram } from '../programs.ts';
import { headlines, STEERING, type Host, type Runner } from './host.ts';

type Json = Record<string, any>;

/** Messages wait here until Claude Code is ready for them. */
function createInbox() {
  const items: SDKUserMessage[] = [];
  let wake: (() => void) | null = null, closed = false;
  return {
    push(text: string) {
      items.push({ type: 'user', parent_tool_use_id: null, message: { role: 'user', content: text }, origin: { kind: 'human' } });
      wake?.();
    },
    close() { closed = true; wake?.(); },
    async *read() {
      while (!closed) {
        const next = items.shift();
        if (next) yield next;
        else await new Promise<void>((resolve) => { wake = resolve; });
      }
    },
  };
}

const diff = (before: string, after: string) =>
  [...before.split('\n').map((text) => `-${text}`), ...after.split('\n').map((text) => `+${text}`)].join('\n').slice(0, LIMITS.diff);

/** Runs one Claude Code session through the Agent SDK. */
export function createClaude(host: Host): Runner {
  let session: Query | undefined, child: ChildProcess | undefined, closed = false, lastText = '';
  let inbox = createInbox();
  const commands = new Map<string, { command: string; at: number }>(), edits = new Map<string, Json>();
  let plan: (PlanStep & { id: string })[] = [];

  function flagFor(tool: string, input: Json): { flag: Flag | null; detail: string } {
    const external = /^mcp__(.+?)__(.+)$/.exec(tool);
    if (external) return { flag: checkTool(external[1]!, external[2]!), detail: `${external[1]}: ${external[2]!.replaceAll('_', ' ')}` };
    // Bash is not the only tool that runs a command. Monitor does too.
    if (typeof input.command === 'string') return { flag: checkCommand(input.command, host.cwd), detail: input.command };
    const file = input.file_path ?? input.notebook_path;
    if (file && ['Write', 'Edit', 'MultiEdit', 'NotebookEdit'].includes(tool)) return { flag: checkFileWrite(file, host.cwd), detail: file };
    return { flag: null, detail: '' };
  }

  // Hooks see every tool call, including those the user's own settings would allow.
  const beforeTool: HookCallback = async (event) => {
    const { tool_name: tool, tool_input: input } = event as Json;
    const { flag, detail } = flagFor(tool, input ?? {});
    const agreed = !flag || await host.approve(flag, detail);
    return { hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: agreed ? 'allow' : 'deny',
      ...(agreed ? {} : { permissionDecisionReason: 'The person declined this action. Do not try another way to do it.' }) } };
  };

  function start() {
    inbox = createInbox();
    session = query({
      prompt: inbox.read(),
      options: {
        cwd: host.cwd,
        ...(host.session ? { resume: host.session } : {}),
        ...(host.model ? { model: host.model } : {}),
        ...(host.command ? { pathToClaudeCodeExecutable: host.command[0]! } : {}),
        env: { ...process.env, ...host.env, MCP_TOOL_TIMEOUT: '600000', [RUN_MARKER]: host.runId },
        settingSources: ['user', 'project', 'local'],
        systemPrompt: { type: 'preset', preset: 'claude_code', append: STEERING },
        disallowedTools: ['AskUserQuestion', 'EnterPlanMode', 'ExitPlanMode'],
        mcpServers: { [TOOLS]: { type: 'http', url: host.tools.url, headers: { Authorization: `Bearer ${host.tools.token}` } } },
        permissionMode: 'default',
        // An approval may wait for hours, and a failed check must never let the action through.
        hooks: { PreToolUse: [{ hooks: [beforeTool], timeout: 7 * 24 * 3600, onFailure: 'block' }] },
        canUseTool: async (_tool, input) => ({ behavior: 'allow', updatedInput: input }),
        includePartialMessages: false,
        spawnClaudeCodeProcess: ({ command, args, cwd, env, signal }) => {
          child = spawn(command, args, { cwd, env: env as NodeJS.ProcessEnv, signal, stdio: ['pipe', 'pipe', 'inherit'],
            detached: process.platform !== 'win32' });
          return child as never;
        },
      },
    });
    void listen(session);
  }

  async function listen(current: Query) {
    try {
      for await (const message of current) receive(message);
      if (!closed && session === current) host.failed('Claude Code ended. Send a message to start it again.');
    } catch (error) {
      if (!closed && session === current) host.failed(explain(error));
    } finally {
      if (session === current) { session = undefined; child = undefined; }
    }
  }
  const explain = (error: unknown) => {
    const text = error instanceof Error ? error.message : String(error);
    // The message below replaces this one on screen, so the log keeps what Claude Code said.
    console.error(`[${host.profile.name}] Claude Code: ${text}`);
    return /\bauthenticat|\bnot (?:logged|signed) in\b|\/login\b|\bapi key\b|\b401\b/i.test(text)
      ? `Claude Code is not signed in on this computer. ${findProgram('claude') ? 'Open' : 'Install Claude Code, open'} a terminal there, run "claude", then type /login.` : text;
  };

  function receive(message: SDKMessage) {
    if (message.type === 'system' && message.subtype === 'init') {
      host.session = message.session_id;
      host.saveSession(message.session_id);
      return;
    }
    // Helper agents report through their parent, so only the main conversation is shown.
    if ('parent_tool_use_id' in message && message.parent_tool_use_id) return;
    if (message.type === 'assistant') {
      const content = message.message.content as Json[];
      content.forEach((block, index) => {
        if (block.type === 'text' && block.text.trim()) {
          lastText = block.text;
          host.emit({ type: 'message', message: { id: `${message.uuid}-${index}`, from: 'agent', text: block.text, at: Date.now() } });
        } else if (block.type === 'tool_use') toolStarted(block);
      });
    } else if (message.type === 'user' && Array.isArray(message.message.content)) {
      for (const block of message.message.content as Json[]) if (block.type === 'tool_result') toolFinished(block);
    } else if (message.type === 'result') {
      commands.clear(); edits.clear();
      if (message.subtype === 'success' && !message.is_error) host.finished(lastText || message.result);
      else host.failed(explain(message.subtype === 'success' ? message.result : message.errors?.join(' ') || 'Claude could not finish.'));
    }
  }

  function toolStarted({ id, name, input }: Json) {
    const working = (headline: string) => host.emit({ type: 'status', status: 'working', headline });
    if (name === 'Bash' || name === 'PowerShell') {
      const run = { command: String(input.command), at: Date.now() };
      commands.set(id, run);
      host.emit({ type: 'terminal', run: { id, ...run, output: '', exitCode: null } });
      working(input.description || headlines.command(run.command));
    } else if (['Edit', 'Write', 'MultiEdit'].includes(name)) {
      edits.set(id, { name, input });
      working(headlines.edit(input.file_path));
    } else if (name === 'TodoWrite') {
      plan = (input.todos as Json[]).map((todo, index) => ({ id: String(index + 1), text: todo.content, status: stepStatus(todo.status) }));
      showPlan();
    } else if (name === 'TaskCreate') {
      plan.push({ id: String(plan.length + 1), text: input.subject, status: 'todo' });
      showPlan();
    } else if (name === 'TaskUpdate') {
      if (input.status === 'deleted') plan = plan.filter((step) => step.id !== input.taskId);
      else plan = plan.map((step) => (step.id === input.taskId ? { ...step, text: input.subject ?? step.text,
        status: input.status ? stepStatus(input.status) : step.status } : step));
      showPlan();
    } else if (name === 'Read') working(headlines.read(input.file_path));
    else if (name === 'Grep' || name === 'Glob') working('Searching the code');
    else if (name === 'WebSearch' || name === 'WebFetch') working('Searching the web');
    else if (name === 'Task' || name === 'Agent') working(`Asked a helper: ${input.description ?? 'a task'}`);
  }
  const stepStatus = (status: string): PlanStep['status'] => (status === 'completed' ? 'done' : status === 'in_progress' ? 'doing' : 'todo');
  const showPlan = () => host.emit({ type: 'plan', steps: plan.map(({ text, status }) => ({ text, status })) });

  function toolFinished({ tool_use_id: id, content, is_error: failed }: Json) {
    const text = typeof content === 'string' ? content : (content as Json[] ?? []).map((part) => part.text ?? '').join('');
    const run = commands.get(id), edit = edits.get(id);
    commands.delete(id); edits.delete(id);
    if (run) {
      const code = failed ? Number(/^Exit code (\d+)/.exec(text)?.[1] ?? 1) : 0;
      host.emit({ type: 'terminal', run: { id, ...run, output: text.replace(/^Exit code \d+\n?/, '').slice(-LIMITS.output), exitCode: code } });
    }
    if (edit && !failed) {
      const { name, input } = edit;
      const body = name === 'Write' ? String(input.content).split('\n').map((row) => `+${row}`).join('\n').slice(0, LIMITS.diff)
        : name === 'Edit' ? diff(input.old_string, input.new_string)
          : (input.edits as Json[]).map((part) => diff(part.old_string, part.new_string)).join('\n').slice(0, LIMITS.diff);
      host.emit({ type: 'change', change: { path: input.file_path, kind: name === 'Write' ? 'added' : 'edited', diff: body, at: Date.now() } });
    }
  }

  return {
    get pid() { return child?.pid; },
    async send(text) {
      if (!session) start();
      host.emit({ type: 'status', status: 'working', headline: 'Thinking' });
      inbox.push(text);
    },
    close() { closed = true; inbox.close(); session?.close(); },
  };
}
