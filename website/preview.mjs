// Serves dist/ on localhost for a local look. Not used in production.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const dist = path.join(path.dirname(fileURLToPath(import.meta.url)), 'dist');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.txt': 'text/plain' };
const port = Number(process.env.PORT) || 4173;

createServer(async (request, response) => {
  const url = new URL(request.url, 'http://localhost');
  const file = path.join(dist, path.normalize(url.pathname === '/' ? '/index.html' : url.pathname));
  try {
    if (!file.startsWith(dist)) throw new Error('outside dist');
    const body = await readFile(file);
    // The same policy the page is designed for: everything self-hosted.
    response.writeHead(200, {
      'content-type': types[path.extname(file)] || 'application/octet-stream',
      'content-security-policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'",
    });
    response.end(body);
  } catch {
    response.writeHead(404, { 'content-type': 'text/html' });
    response.end(await readFile(path.join(dist, '404.html')));
  }
}).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}`));
