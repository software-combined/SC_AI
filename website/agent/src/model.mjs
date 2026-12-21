// One conversation with Claude on Amazon Bedrock. The model reads the change,
// edits the listed website files if they are now wrong, and records a decision.
import { readFileSync } from 'node:fs';
import { AnthropicBedrock } from '@anthropic-ai/bedrock-sdk';
import { BetaFallbackState, betaRefusalFallbackMiddleware } from '@anthropic-ai/sdk';
import { betaZodTool } from '@anthropic-ai/sdk/helpers/beta/zod';
import { z } from 'zod';

const SYSTEM = readFileSync(new URL('../prompt.md', import.meta.url), 'utf8');
const MAX_TURNS = 60;
const DIFF_LIMIT = 200_000;

export function bedrockClient(options = {}) {
  return new AnthropicBedrock({
    // Safety classifiers can decline a change that touches security tooling.
    middleware: [betaRefusalFallbackMiddleware([{ model: 'global.anthropic.claude-opus-4-8' }])],
    ...options,
  });
}

export function buildRequest(sections, diffFor) {
  const files = [...new Set(sections.flatMap((section) => section.changed))];
  const omitted = [];
  let diffs = '';
  for (const file of files) {
    const diff = diffFor(file);
    if (diffs.length + diff.length > DIFF_LIMIT) omitted.push(file);
    else diffs += `${diff}\n`;
  }
  const list = sections.map((section) => [
    `- ${section.id}: ${section.about}`,
    `  Website files: ${section.files.join(', ')}`,
    `  Changed source files: ${section.changed.join(', ')}`,
  ].join('\n')).join('\n');
  const rest = omitted.length
    ? `\nThese diffs are not shown because of their size. Read the files instead:\n${omitted.join('\n')}\n`
    : '';
  return `Website sections whose source changed:\n${list}\n${rest}\n<diff>\n${diffs}</diff>`;
}

export async function review({ client, model, workspace, sections, diffFor }) {
  let decision;
  const tools = [
    betaZodTool({
      name: 'list_files',
      description: 'List tracked repository files whose path starts with a prefix.',
      inputSchema: z.object({ prefix: z.string() }),
      run: ({ prefix }) => workspace.list(prefix),
    }),
    betaZodTool({
      name: 'read_file',
      description: 'Read a tracked repository file. Long files are returned in parts; use offset to read on.',
      inputSchema: z.object({ path: z.string(), offset: z.number().int().min(0).optional() }),
      run: ({ path, offset }) => workspace.read(path, offset),
    }),
    betaZodTool({
      name: 'replace_text',
      description: 'Replace text in one of the listed website files. old_text must occur exactly once.',
      inputSchema: z.object({ path: z.string(), old_text: z.string(), new_text: z.string() }),
      run: ({ path, old_text, new_text }) => workspace.replace(path, old_text, new_text),
    }),
    betaZodTool({
      name: 'record_decision',
      description: 'Record the outcome once, after all edits are made. This ends the review.',
      inputSchema: z.object({
        summary: z.string().describe('One plain sentence, for a list of runs.'),
        reasons: z.string().describe('What changed on the website and why, or why nothing needed to change. Markdown.'),
      }),
      run: (input) => {
        decision = input;
        return 'Recorded.';
      },
    }),
  ];
  const final = await client.beta.messages.toolRunner({
    model,
    max_tokens: 16_000,
    max_iterations: MAX_TURNS,
    output_config: { effort: 'medium' },
    cache_control: { type: 'ephemeral' },
    system: SYSTEM,
    tools,
    messages: [{ role: 'user', content: buildRequest(sections, diffFor) }],
  }, { fallbackState: new BetaFallbackState() });
  // Edits without a recorded decision mean the model stopped part-way.
  if (final.stop_reason !== 'end_turn' || !decision) {
    throw new Error(`The model stopped without a decision (${final.stop_reason}).`);
  }
  return decision;
}
