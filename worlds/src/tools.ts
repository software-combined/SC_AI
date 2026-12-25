import { randomUUID } from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import { TOOLS } from './names.ts';
import { LIMITS, type Canvas, type Need } from '../shared/state.ts';

export interface ToolHost {
  cwd: string;
  show(canvas: Canvas): void;
  ask(need: Need): void;
}

const IMAGES: Record<string, string> = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif' };
const reply = (text: string, isError = false) => ({ content: [{ type: 'text' as const, text }], isError });

/** The shared tools that make agents visual. Codex and Claude both use them. */
export function createTools(host: ToolHost): McpServer {
  const server = new McpServer({ name: TOOLS, version: '0.1.0' });
  server.registerTool('show', {
    title: 'Show on my screen',
    description: 'Put a picture on your screen in the shared workplace. Prefer an SVG with a 1200 by 750 viewBox, large text and few words. HTML is shown without scripts or network access. Use image_path for a PNG, JPEG, WebP or GIF file on this computer, such as a screenshot.',
    inputSchema: {
      title: z.string().max(80).describe('What the picture shows, in a few words'),
      svg: z.string().optional(), html: z.string().optional(),
      image_path: z.string().optional(), text: z.string().optional(),
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  }, async ({ title, svg, html, image_path: file, text }) => {
    let format: Canvas['format'], content: string;
    if (svg) { format = 'svg'; content = svg; }
    else if (html) { format = 'html'; content = html; }
    else if (file) {
      const type = IMAGES[path.extname(file).toLowerCase()];
      if (!type) return reply('Use a PNG, JPEG, WebP or GIF file.', true);
      const bytes = await fs.readFile(path.resolve(host.cwd, file)).catch(() => null);
      if (!bytes) return reply('That file could not be read.', true);
      format = 'image'; content = `data:${type};base64,${bytes.toString('base64')}`;
    } else if (text) { format = 'text'; content = text; }
    else return reply('Give one of svg, html, image_path or text.', true);
    if (content.length > LIMITS.canvas) return reply('That is too large. Keep it under about 1 MB.', true);
    host.show({ title, format, content, at: Date.now() });
    return reply('It is on your screen.');
  });
  server.registerTool('ask', {
    title: 'Ask the person',
    description: 'Ask the person to decide something. It appears on their phone as buttons. End your turn after calling this. The answer arrives as the next message.',
    inputSchema: {
      question: z.string().max(160).describe('One short question'),
      why: z.string().max(400).default('').describe('What depends on the answer'),
      options: z.array(z.object({
        label: z.string().max(60), picture: z.string().max(60_000).optional().describe('A small SVG with a 320 by 200 viewBox'),
      })).min(2).max(4),
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  }, async ({ question, why, options }) => {
    host.ask({
      id: randomUUID(), kind: 'question', title: question, detail: why, critical: false, at: Date.now(),
      options: options.map(({ label, picture }, index) => ({ id: String(index + 1), label, ...(picture ? { picture } : {}) })),
    });
    return reply('The question is with the person. End your turn now. The answer will arrive as the next message.');
  });
  return server;
}
