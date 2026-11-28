// Re-render the Reply deck in ./project to ../Reply-pitch-deck.pdf and ../png/ (one PNG per slide).
//
// Run from this folder (pitches/Reply/slides/source):
//   npm install playwright @fontsource/domine @fontsource/nunito-sans
//   npx playwright install chromium
//   node export.js
//
// The page is built in memory and served to the browser locally: nothing is fetched from the network.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const deckRoot = __dirname; // holds project/
const fontDir = process.env.FONT_DIR || path.join(__dirname, 'node_modules', '@fontsource');
const outDir = process.env.OUT_DIR || path.join(__dirname, '..');

const FACES = [
  ['Domine', 400, 'domine/files/domine-latin-400-normal.woff2'],
  ['Domine', 700, 'domine/files/domine-latin-700-normal.woff2'],
  ['Nunito Sans', 400, 'nunito-sans/files/nunito-sans-latin-400-normal.woff2'],
  ['Nunito Sans', 600, 'nunito-sans/files/nunito-sans-latin-600-normal.woff2'],
  ['Nunito Sans', 700, 'nunito-sans/files/nunito-sans-latin-700-normal.woff2'],
];

// Simple stand-ins for the Slides app's own icons and arrow shapes.
const ICONS = {
  Search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>',
  Globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18"/>',
  Play: '<polygon points="8 5 19 12 8 19 8 5"/>',
};

const BASE_CSS = [
  '* { margin: 0 }',
  'body { font: 32px/1.2 sans-serif }',
  'body > section { width: 1920px !important; height: 1080px !important; overflow: hidden !important; box-sizing: border-box !important; position: relative; isolation: isolate }',
  'section[hidden], aside, noscript { display: none !important }',
  'h1 { font-size: 96px; font-weight: 600 } h2 { font-size: 64px; font-weight: 600 } h3 { font-size: 44px; font-weight: 600 }',
  'p, li, h1, h2, h3, td, th { overflow-wrap: break-word; text-wrap: pretty }',
  'table { width: 100%; border-collapse: separate; border-spacing: 0; border: solid #0003; border-width: 2px 0 0 2px }',
  'th, td { padding: .35em .6em; text-align: left; border: solid #0003; border-width: 0 2px 2px 0 }',
  'x-shape, x-icon, x-embed { display: block }',
].join(' ');

const EXTRA_CSS = [
  'x-shape[kind=arrow-right] { clip-path: polygon(0% 30%, 60% 30%, 60% 0%, 100% 50%, 60% 100%, 60% 70%, 0% 70%) }',
  '.rise { animation: none !important }',
  'svg.card-icon { display: block }',
  '.cols, .proof, .spacer { min-height: 0 }',
  '@page { size: 1920px 1080px; margin: 0 }',
  'body > section { break-after: page }',
].join(' ');

(async () => {
  const deck = JSON.parse(fs.readFileSync(path.join(deckRoot, 'project', 'deck.json'), 'utf8'));
  const faces = FACES.map(([family, weight], i) =>
    "@font-face{font-family:'" + family + "';font-weight:" + weight + ';src:url(/fonts/' + i + ".woff2) format('woff2')}").join('');

  let slides = deck.order
    .map((id) => fs.readFileSync(path.join(deckRoot, 'project', 'slides', id + '.html'), 'utf8'))
    .join('\n');
  slides = slides.replace(/<x-icon name="(\w+)"([^>]*)><\/x-icon>/g, (m, name, attrs) =>
    '<svg viewBox="0 0 24 24"' + attrs + ' fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + (ICONS[name] || '') + '</svg>');

  const html = '<!doctype html><html><head><meta charset="utf-8"><style>' + BASE_CSS + faces +
    '</style><link rel="stylesheet" href="/project/deck.css"><style>' + EXTRA_CSS + '</style></head><body>' + slides + '</body></html>';

  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP * ^NOTFOUND'] });
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1920, height: 1080 } });
  const page = await context.newPage();
  const projectDir = path.join(deckRoot, 'project');
  let navigated = false;

  await page.route('**/*', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (req.isNavigationRequest()) {
      if (navigated) return route.abort('aborted');
      navigated = true;
      return route.fulfill({ status: 200, contentType: 'text/html', body: html });
    }
    if (url.pathname.startsWith('/project/')) {
      const file = path.normalize(path.join(deckRoot, decodeURIComponent(url.pathname)));
      if (!file.startsWith(projectDir + path.sep)) return route.abort('aborted');
      return route.fulfill({ path: file });
    }
    if (url.pathname.startsWith('/fonts/')) {
      const face = FACES[parseInt(path.basename(url.pathname), 10)];
      if (!face) return route.abort('aborted');
      return route.fulfill({ path: path.join(fontDir, face[2]), contentType: 'font/woff2' });
    }
    return route.abort('aborted');
  });

  await page.goto('http' + '://deck.local/');
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(1500);

  fs.mkdirSync(path.join(outDir, 'png'), { recursive: true });
  const sections = await page.$$('body > section');
  for (let i = 0; i < sections.length; i++) {
    await sections[i].scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    const name = 'slide-' + String(i + 1).padStart(2, '0') + '-' + deck.order[i] + '.png';
    await sections[i].screenshot({ path: path.join(outDir, 'png', name), animations: 'disabled' });
  }
  await page.pdf({ path: path.join(outDir, 'Reply-pitch-deck.pdf'), width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });
  await browser.close();
  console.log('Rendered ' + sections.length + ' slides to ' + outDir);
})();
