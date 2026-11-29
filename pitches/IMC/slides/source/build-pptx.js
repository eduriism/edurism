const pptxgen = require('pptxgenjs');
const fs = require('fs'); const path = require('path');
const React = require('react'); const RDS = require('react-dom/server'); const sharp = require('sharp');
const { FiSearch, FiGlobe, FiPlay } = require('react-icons/fi');
const SRC = process.argv[2], OUT = process.argv[3];
const notes = id => { const t = fs.readFileSync(path.join(SRC, 'slides', id + '.html'), 'utf8'); const m = t.match(/<aside>([\s\S]*?)<\/aside>/); return m ? m[1].trim() : ''; };
// Palette from branding/README.md (same as the app).
const INK='102C40', PAPER='F7FAFC', CARD='DDE5EC', SOFT='566B7E', SOFTD='A9BDCE', BLUE='102C40', ORANGE='F2603F', BLUET='102C40', BLUEL='DBFF00', ORANGEL='F2603F', GREY='A9BDCE', HARBOR='1F4A68';
const H='Domine', B='Nunito Sans';
const icon = async (Comp, color) => { const svg = RDS.renderToStaticMarkup(React.createElement(Comp, { size: 256, color: '#' + color })); const buf = await sharp(Buffer.from(svg)).png().toBuffer(); return 'image/png;base64,' + buf.toString('base64'); };
(async () => {
  const pres = new pptxgen(); pres.layout = 'LAYOUT_WIDE'; pres.title = 'Edurism — IMC pitch';
  pres.theme = { headFontFace: H, bodyFontFace: B };
  const M = 0.89, W = 13.333 - 2 * M;
  const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: B, color: SOFT, fontSize: 16, valign: 'top' }, o));
  const eyebrow = (s, text, color, y = 0.6) => T(s, text.toUpperCase(), { x: M, y, w: W, h: 0.3, fontSize: 12, bold: true, charSpacing: 2, color });
  const title = (s, text, color = INK, y = 0.95) => T(s, text, { x: M, y, w: W, h: 0.65, fontFace: H, bold: true, fontSize: 32, color });
  const source = (s, text) => T(s, text, { x: M, y: 6.85, w: W, h: 0.3, fontSize: 12 });
  const card = (s, x, y, w, h, fill = CARD) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.11 });

  // 1 cover
  let s = pres.addSlide(); s.background = { color: INK };
  eyebrow(s, 'Edurism · IMC Charity Challenge · hackaTUM 2026', ORANGEL);
  T(s, [{ text: 'Is it the ', options: {} }, { text: 'maths', options: { color: BLUEL } }, { text: ',', options: { breakLine: true } }, { text: 'or the ' }, { text: 'language', options: { color: ORANGEL } }, { text: '?' }],
    { x: M, y: 1.0, w: W, h: 1.9, fontFace: H, bold: true, fontSize: 48, color: PAPER, lineSpacingMultiple: 1.0 });
  T(s, 'Edurism finds where a pupil’s maths broke — and whether language is in the way.', { x: M, y: 3.15, w: W, h: 0.9, fontSize: 22, color: SOFTD });
  T(s, 'Aditya · Daniel · Furkan · Jesus', { x: M, y: 6.6, w: W, h: 0.3, fontSize: 12, color: SOFTD });
  s.addNotes(notes('cover'));

  // 2, 4 dividers
  const divider = (id, eb, t) => { const d = pres.addSlide(); d.background = { color: INK }; eyebrow(d, eb, ORANGEL, 3.0); title(d, t, PAPER, 3.35); d.addNotes(notes(id)); };
  divider('demo-language', 'Demo · Pupil 1', 'A maths question in a language you can’t read');

  // 3 bridge
  s = pres.addSlide(); s.background = { color: PAPER };
  eyebrow(s, 'The Bridge · a charity IMC sponsors', BLUET); title(s, 'A real problem at a charity IMC sponsors');
  T(s, 'Dutch maths is wordy', { x: M, y: 1.95, w: 5.2, h: 0.45, fontFace: H, bold: true, fontSize: 22, color: INK });
  T(s, 'That’s The Bridge’s own description: they teach language too, and run a dedicated word-problem day.', { x: M, y: 2.45, w: 5.2, h: 1.0 });
  T(s, 'Newcomers are part of it', { x: M, y: 3.75, w: 5.2, h: 0.45, fontFace: H, bold: true, fontSize: 22, color: INK });
  T(s, 'The trial of their programme included recent immigrants who might speak very little Dutch.', { x: M, y: 4.25, w: 5.2, h: 1.0 });
  s.addChart(pres.charts.BAR, [{ name: 'Gain (SD)', labels: ['Maths without words', 'Word problems'], values: [0.72, 0.44] }], {
    x: 6.75, y: 1.95, w: 5.7, h: 3.6, barDir: 'bar', chartColors: [BLUE, ORANGE], varyColors: true,
    showTitle: true, title: 'Gains after one semester of tutoring (SD vs control)', titleFontFace: '+mn-lt', titleFontSize: 14, titleColor: INK,
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '+0.00', dataLabelFontFace: '+mn-lt', dataLabelFontSize: 14, dataLabelColor: INK,
    catAxisLabelFontFace: '+mn-lt', catAxisLabelFontSize: 13, catAxisLabelColor: INK, catAxisOrientation: 'maxMin',
    valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 0.9, valGridLine: { style: 'none' }, catGridLine: { style: 'none' }, showLegend: false, barGapWidthPct: 60 });
  T(s, 'Trial of The Bridge’s programme, 98 pupils', { x: 6.75, y: 5.55, w: 5.7, h: 0.3, fontSize: 12 });
  source(s, 'Sources: The Bridge, tbli.nl · de Ree, Maggioni, Paulle, Rossignoli & Walentek (2021), SocArXiv');
  s.addNotes(notes('bridge'));

  divider('demo-maths', 'Demo · Pupil 2', 'When it is the maths');

  // 5 how
  s = pres.addSlide(); s.background = { color: PAPER };
  eyebrow(s, 'Under the hood', BLUET); title(s, 'How Edurism decides');
  const pw = (W - 0.6) / 2;
  [[M, 'Where did it break?', 'A concept on the map of prerequisites — or nowhere.', BLUE], [M + pw + 0.6, 'Is language in the way?', 'Yes or no: the same maths, asked in the pupil’s own language.', ORANGE]].forEach(([x, h, b, c]) => {
    card(s, x, 1.9, pw, 1.25); s.addShape(pres.shapes.OVAL, { x: x + 0.25, y: 2.05, w: 0.22, h: 0.22, fill: { color: c }, line: { color: c } });
    T(s, h, { x: x + 0.6, y: 1.98, w: pw - 0.8, h: 0.45, fontFace: H, bold: true, fontSize: 20, color: INK });
    T(s, b, { x: x + 0.6, y: 2.45, w: pw - 0.8, h: 0.6, fontSize: 15 }); });
  T(s, '×', { x: M + pw, y: 2.2, w: 0.6, h: 0.6, fontFace: H, bold: true, fontSize: 28, color: INK, align: 'center' });
  const sw = (W - 2 * 0.7) / 3;
  [['1 · Ask', 'the question expected to tell us the most'], ['2 · Update', 'the odds of every pair, allowing for slips and lucky guesses'], ['3 · Stop', 'at 90% sure, or after 12 questions']].forEach(([h, b], i) => {
    const x = M + i * (sw + 0.7); card(s, x, 3.45, sw, 1.65);
    T(s, h, { x: x + 0.25, y: 3.6, w: sw - 0.5, h: 0.45, fontFace: H, bold: true, fontSize: 20, color: INK });
    T(s, b, { x: x + 0.25, y: 4.1, w: sw - 0.5, h: 0.9, fontSize: 15 });
    if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + sw + 0.15, y: 4.12, w: 0.4, h: 0.3, fill: { color: GREY }, line: { color: GREY } }); });
  card(s, M, 5.4, W, 0.6, INK);
  T(s, 'AI reads the problem once, to find where to start · then no AI calls: in the browser, private, nearly free per pupil', { x: M + 0.25, y: 5.52, w: W - 0.5, h: 0.4, fontSize: 16, color: PAPER });
  s.addNotes(notes('how'));

  // 6 proof
  s = pres.addSlide(); s.background = { color: PAPER };
  eyebrow(s, 'How we know it works', BLUET); title(s, 'How we tested it');
  s.addChart(pres.charts.BAR, [{ name: 'Full diagnosis correct', labels: ['Edurism (ours) · 10.6 questions', 'Ask all 32 questions', 'Gap-finder without a language check · 8.8 questions', 'Naive walk-back · 6.7 questions'], values: [82.2, 81.6, 62.3, 39.2] }], {
    x: M, y: 1.85, w: 7.4, h: 4.5, barDir: 'bar', varyColors: true, chartColors: [BLUE, GREY, GREY, GREY],
    showTitle: true, title: 'Full diagnosis correct · 1,000 simulated learners, 30% with a language barrier', titleFontFace: '+mn-lt', titleFontSize: 13, titleColor: INK,
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0.0"%"', dataLabelFontFace: '+mn-lt', dataLabelFontSize: 14, dataLabelColor: INK,
    catAxisLabelFontFace: '+mn-lt', catAxisLabelFontSize: 12, catAxisLabelColor: INK, catAxisOrientation: 'maxMin',
    valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { style: 'none' }, catGridLine: { style: 'none' }, showLegend: false, barGapWidthPct: 50 });
  const cx = M + 8.0;
  T(s, 'Pupils whose only problem is language, labelled “bad at maths”', { x: cx, y: 1.9, w: 3.5, h: 0.8, fontSize: 16, bold: true, color: INK });
  T(s, '100%', { x: cx, y: 2.8, w: 3.5, h: 0.8, fontFace: H, bold: true, fontSize: 48, color: INK });
  T(s, 'Gap-finder without a language check', { x: cx, y: 3.6, w: 3.5, h: 0.3, fontSize: 12 });
  T(s, '0%', { x: cx, y: 4.1, w: 3.5, h: 0.8, fontFace: H, bold: true, fontSize: 48, color: BLUET });
  T(s, 'Edurism', { x: cx, y: 4.9, w: 3.5, h: 0.3, fontSize: 12 });
  source(s, 'Our simulation · answer noise deliberately misspecified · language-only group is small · not yet tested with real pupils');
  s.addNotes(notes('proof'));

  // 7 impact
  s = pres.addSlide(); s.background = { color: PAPER };
  eyebrow(s, 'Impact', BLUET); title(s, 'What changes, at The Bridge and beyond');
  [['48 hours', 'of training: tutors need no teaching degree', 0], ['300 → 1,500', 'pupils a year by 2029: their growth goal', 3.0]].forEach(([n, l, dx]) => {
    T(s, n, { x: M + dx, y: 1.85, w: 2.9, h: 0.6, fontFace: H, bold: true, fontSize: 32, color: INK });
    T(s, l, { x: M + dx, y: 2.45, w: 2.9, h: 0.5, fontSize: 12 }); });
  T(s, 'In week one, for every pupil, every tutor gets:', { x: M, y: 3.05, w: W, h: 0.3, fontSize: 12 });
  const icons = [await icon(FiSearch, BLUE), await icon(FiGlobe, ORANGE), await icon(FiPlay, INK)];
  const cw = (W - 0.6) / 3;
  [['Where it broke', 'the root concept, not just a score'], ['Is it language?', 'and the exact words to work on'], ['Where to start', 'the shortest path back to the goal']].forEach(([h, b], i) => {
    const x = M + i * (cw + 0.3); card(s, x, 3.4, cw, 1.75);
    s.addImage({ data: icons[i], x: x + 0.25, y: 3.58, w: 0.32, h: 0.32, altText: h });
    T(s, h, { x: x + 0.25, y: 4.0, w: cw - 0.5, h: 0.45, fontFace: H, bold: true, fontSize: 20, color: INK });
    T(s, b, { x: x + 0.25, y: 4.48, w: cw - 0.5, h: 0.6, fontSize: 15 }); });
  card(s, M, 5.4, W, 0.95, INK);
  T(s, 'Beyond Amsterdam: Bon Timoun, also sponsored by IMC, supports three primary schools in Haiti, where 95% are fluent only in Creole but lessons and exams are mostly in French.', { x: M + 0.25, y: 5.52, w: W - 0.5, h: 0.75, fontSize: 15, color: PAPER });
  source(s, 'Sources: The Bridge, tbli.nl · Bon Timoun, bontimoun.com · MIT-Haiti Initiative, haiti.mit.edu');
  s.addNotes(notes('impact'));

  // 8 close
  s = pres.addSlide(); s.background = { color: HARBOR };
  eyebrow(s, 'Edurism', PAPER);
  T(s, 'Is it the maths, or the language? Edurism finds out in about ten questions.', { x: M, y: 0.95, w: W, h: 1.4, fontFace: H, bold: true, fontSize: 32, color: PAPER });
  T(s, 'Next steps', { x: M, y: 2.7, w: W, h: 0.45, fontFace: H, bold: true, fontSize: 22, color: PAPER });
  T(s, [
    { text: 'Pilot with The Bridge’s tutors — we’d love an intro', options: { bullet: { type: 'number' }, breakLine: true } },
    { text: 'A no-text version for pupils who only speak Dutch', options: { bullet: { type: 'number' }, breakLine: true } },
    { text: 'Validate with real pupils against tutors’ judgement', options: { bullet: { type: 'number' } } }],
    { x: M, y: 3.25, w: W, h: 1.6, fontSize: 16, color: PAPER, paraSpaceAfter: 8 });
  T(s, 'Aditya · Daniel · Furkan · Jesus · Thank you', { x: M, y: 6.6, w: W, h: 0.3, fontSize: 12, color: PAPER });
  s.addNotes(notes('close'));

  // 9 run of show
  s = pres.addSlide(); s.background = { color: PAPER };
  eyebrow(s, 'Team only · not presented', BLUET); title(s, 'Run of show');
  const rows = [['Time', 'Block', 'On screen', 'Key line'],
    ['0:00–0:05', 'Cover', 'Slide 1', '“Quick maths test. You have ten seconds.”'], ['0:05–0:35', 'Pupil 1: language', 'App', 'Can’t read it, own language, “it’s the language”'],
    ['0:35–1:00', 'The real case', 'Slide 3', 'The Bridge: wordy maths, 0.72 vs 0.44'], ['1:00–1:30', 'Pupil 2: maths', 'App', 'Gap in adding fractions, where to start'],
    ['1:30–1:55', 'How it works', 'Slide 5', 'A pair of hypotheses; ask, update, stop at 90%; AI only reads the problem'], ['1:55–2:15', 'How we tested it', 'Slide 6', 'As accurate as 32 questions, with a third of them'],
    ['2:15–2:45', 'Impact', 'Slide 7', 'Week one at The Bridge; Haiti'], ['2:45–3:00', 'Close', 'Slide 8', 'Tagline, next steps, ask for an intro'], ['3:00–5:00', 'Q&A', 'Slide 8', 'Owners in this slide’s notes']];
  s.addTable(rows.map((r, i) => r.map(c => ({ text: c, options: i === 0 ? { bold: true, fill: { color: CARD } } : {} }))), { x: M, y: 1.85, w: W, colW: [1.6, 2.4, 1.6, W - 5.6], fontFace: B, fontSize: 12, color: INK, border: { type: 'solid', pt: 0.5, color: 'D8D2C6' } });
  s.addNotes(notes('run-of-show'));

  await pres.writeFile({ fileName: OUT }); console.log('written', OUT);
})();
