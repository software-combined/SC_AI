import http from 'node:http';
import type { AddressInfo } from 'node:net';

/** One reply from the model. The agent programs are real; only the model behind them is scripted. */
export type Step =
  | { say: string }
  | { run: string }
  | { tool: 'show' | 'ask'; input: Record<string, unknown> }
  | { write: string; content: string }
  | { use: string; input: Record<string, unknown> }
  | { hold: number; say: string };

type Json = Record<string, any>;

/** Speaks enough of the OpenAI Responses and Anthropic Messages streams to drive Codex and Claude Code. */
export async function startScriptedModel(steps: Step[]) {
  const queue = [...steps], requests: Json[] = [];
  let count = 0;
  const server = http.createServer((request, response) => {
    let body = '';
    request.on('data', (part) => { body += part; });
    request.on('end', () => {
      const { pathname } = new URL(request.url!, 'http://local');
      const input = (body ? JSON.parse(body) : {}) as Json;
      const send = (type: string, data: Json) => response.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
      const stream = () => response.writeHead(200, { 'content-type': 'text/event-stream' });
      const next = (): Step => queue.shift() ?? { say: 'Nothing left to do.' };
      if (pathname.endsWith('/responses')) {
        requests.push(input); stream();
        const step = next(), id = `step_${++count}`;
        const finish = () => {
          if (response.destroyed) return;
          send('response.created', { response: { id } });
          const call = (name: string, args: Json, extra: Json = {}) => ({ type: 'function_call', id, call_id: `call_${count}`, name, arguments: JSON.stringify(args), ...extra });
          const item = 'say' in step ? { type: 'message', role: 'assistant', id, content: [{ type: 'output_text', text: step.say }] }
            : 'run' in step ? call('exec_command', { cmd: step.run })
              : 'tool' in step ? call(step.tool, step.input, { namespace: 'mcp__worlds' })
                : 'use' in step ? call(step.use, step.input)
                  : call('exec_command', { cmd: `cat > '${step.write}' <<'END'\n${step.content}\nEND` });
          send('response.output_item.done', { output_index: 0, item });
          send('response.completed', { response: { id, usage: { input_tokens: 1, output_tokens: 1, total_tokens: 2 } } });
          response.end();
        };
        if ('hold' in step) setTimeout(finish, step.hold); else finish();
      } else if (pathname.endsWith('/messages')) {
        stream();
        // Claude Code also makes small side requests, such as naming the session. They carry no tools.
        const main = Array.isArray(input.tools) && input.tools.length > 3;
        if (main) requests.push(input);
        const step: Step = main ? next() : { say: 'ok' }, id = `toolu_${++count}`;
        const finish = () => {
          if (response.destroyed) return;
          const block = 'say' in step ? { type: 'text', text: '' }
            : { type: 'tool_use', id, input: {}, name: 'run' in step ? 'Bash' : 'tool' in step ? `mcp__worlds__${step.tool}` : 'use' in step ? step.use : 'Write' };
          const args = 'run' in step ? { command: step.run, description: 'Run a command' } : 'tool' in step || 'use' in step ? step.input
            : 'write' in step ? { file_path: step.write, content: step.content } : {};
          send('message_start', { message: { id: `msg_${count}`, type: 'message', role: 'assistant', model: input.model, content: [], stop_reason: null, usage: { input_tokens: 1, output_tokens: 1 } } });
          send('content_block_start', { index: 0, content_block: block });
          send('content_block_delta', { index: 0, delta: 'say' in step ? { type: 'text_delta', text: step.say } : { type: 'input_json_delta', partial_json: JSON.stringify(args) } });
          send('content_block_stop', { index: 0 });
          send('message_delta', { delta: { stop_reason: 'say' in step ? 'end_turn' : 'tool_use' }, usage: { output_tokens: 1 } });
          send('message_stop', {});
          response.end();
        };
        if ('hold' in step) setTimeout(finish, step.hold); else finish();
      } else response.writeHead(200, { 'content-type': 'application/json' }).end(pathname.endsWith('count_tokens') ? '{"input_tokens":1}' : '{"data":[]}');
    });
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, requests,
    push: (...more: Step[]) => { queue.push(...more); },
    close: () => { server.closeAllConnections(); server.close(); },
  };
}
