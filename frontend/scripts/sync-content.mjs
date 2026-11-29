// Copies the shared content/ folder into public/content/ so Vite serves it at /content/.
// Until content/content.json lands on main, falls back to the local fixture.
//
// Copies over the existing files instead of deleting the folder first, so a running dev server
// never serves a half-empty folder (a page fetching a bank file mid-sync got index.html back).
// Files that no longer exist in content/ are removed afterwards.
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const frontend = join(here, '..');
const source = join(frontend, '..', 'content');
const target = join(frontend, 'public', 'content');
const fixture = join(frontend, 'src', 'content', 'fixture', 'content.json');

// Only what the app reads: no docs, and not the staging files in content/sources/.
const wanted = (path) => !path.endsWith('.md') && !/^sources([\\/]|$)/.test(relative(source, path));

function removeStale(dir) {
  for (const name of readdirSync(dir)) {
    const t = join(dir, name);
    const s = join(source, relative(target, t));
    if (!existsSync(s) || !wanted(s)) rmSync(t, { recursive: true, force: true });
    else if (statSync(t).isDirectory()) removeStale(t);
  }
}

mkdirSync(target, { recursive: true });
if (existsSync(join(source, 'content.json'))) {
  cpSync(source, target, { recursive: true, filter: (path) => path === source || wanted(path) });
  removeStale(target);
  console.log('sync-content: copied ../content → public/content');
} else {
  rmSync(target, { recursive: true, force: true });
  mkdirSync(target, { recursive: true });
  cpSync(fixture, join(target, 'content.json'));
  console.warn('sync-content: ../content/content.json not found, using the local fixture');
}
