// Copies the shared content/ folder into public/content/ so Vite serves it at /content/.
// Until content/content.json lands on main, falls back to the local fixture.
import { cpSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const frontend = join(here, '..');
const source = join(frontend, '..', 'content');
const target = join(frontend, 'public', 'content');
const fixture = join(frontend, 'src', 'content', 'fixture', 'content.json');

rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });

if (existsSync(join(source, 'content.json'))) {
  cpSync(source, target, {
    recursive: true,
    // Only what the app reads: no docs, and not the staging files in content/sources/.
    filter: (path) =>
      !path.endsWith('.md') && !/[\\/]sources([\\/]|$)/.test(path.slice(source.length)),
  });
  console.log('sync-content: copied ../content → public/content');
} else {
  cpSync(fixture, join(target, 'content.json'));
  console.warn('sync-content: ../content/content.json not found, using the local fixture');
}
