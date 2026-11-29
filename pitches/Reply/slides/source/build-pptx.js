// Build the editable PowerPoint of the Reply deck: slides/Reply-pitch-deck.pptx
//
// Run from pitches/Reply/slides/source:
//   npm install pptxgenjs
//   node build-pptx.js project ../Reply-pitch-deck.pptx ../videos
//
// Videos: put the two MP4s in ../videos/ with these exact names, then run the command again.
//   Reply-demo-1-language.mp4  → slide 3 (full slide)
//   Reply-demo-2-maths.mp4     → slide 4 (full slide)
// If a video is missing, its slide gets a dashed placeholder that says what to insert.
//
// Speaker notes are read from each slide's <aside> in project/slides/. Layout and on-screen text are
// written here: after changing a slide's text in the HTML, change it here too and rebuild.
// Fonts: install Domine and Nunito Sans on the presenting laptop (Google Fonts), or PowerPoint substitutes them.
const pptxgen = require('pptxgenjs');
const fs = require('fs'); const path = require('path');
const SRC = process.argv[2] || 'project', OUT = process.argv[3] || '../Reply-pitch-deck.pptx', VID = process.argv[4] || '../videos';
const decode = (t) => t.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
const notes = (id) => { const t = fs.readFileSync(path.join(SRC, 'slides', id + '.html'), 'utf8'); const m = t.match(/<aside>([\s\S]*?)<\/aside>/); return m ? decode(m[1].trim()) : ''; };
// Palette from branding/README.md (same as the app).
const INK = '102C40', PAPER = 'F7FAFC', CARD = 'DDE5EC', SOFT = '566B7E', SOFTD = 'A9BDCE', BLUE = '102C40', ORANGE = 'F2603F', BLUET = '102C40', ORANGET = 'B8401F', BLUEL = 'DBFF00', ORANGEL = 'F2603F', GREY = 'A9BDCE', RULE = 'DDE5EC', HARBOR = '1F4A68';
const H = 'Domine', B = 'Nunito Sans';

const pres = new pptxgen(); pres.layout = 'LAYOUT_WIDE'; pres.title = 'Edurism — Reply pitch';
pres.theme = { headFontFace: H, bodyFontFace: B };
const SW = 13.333, SH = 7.5, M = 0.89, W = SW - 2 * M;
const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: B, color: SOFT, fontSize: 16, valign: 'top' }, o));
const eyebrow = (s, text, color, y = 0.6) => T(s, text.toUpperCase(), { x: M, y, w: W, h: 0.3, fontSize: 12, bold: true, charSpacing: 2, color });
const title = (s, text, color = INK, y = 0.95) => T(s, text, { x: M, y, w: W, h: 0.65, fontFace: H, bold: true, fontSize: 32, color });
const source = (s, text, y = 6.75) => T(s, text, { x: M, y, w: W, h: 0.45, fontSize: 12 });
const card = (s, x, y, w, h, fill = CARD) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.11 });
const edge = (s, x, y, h, color) => s.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.07, h, fill: { color }, line: { color } });
const band = (s, y, h, text, fontSize = 16) => { card(s, M, y, W, h, INK); T(s, text, { x: M + 0.25, y: y + 0.13, w: W - 0.5, h: h - 0.2, fontSize, color: PAPER }); };
const arrow = (s, x, y) => s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w: 0.4, h: 0.3, fill: { color: GREY }, line: { color: GREY } });
const table = (s, rows, o, groupRows = [], oursRows = []) => s.addTable(rows.map((r, i) => r.map((c, j) => ({
  text: c, options: Object.assign({},
    i === 0 ? { bold: true, fill: { color: CARD } } : {},
    groupRows.includes(i) ? { bold: true, fill: { color: INK }, color: PAPER } : {},
    oursRows.includes(i) ? { bold: true, color: BLUET } : {},
    (o.right || []).includes(j) ? { align: 'right' } : {},
    (o.center || []).includes(j) ? { align: 'center' } : {}),
}))), Object.assign({ x: M, fontFace: B, fontSize: 12, color: INK, border: { type: 'solid', pt: 0.5, color: RULE }, margin: [3, 6, 3, 6] }, o.opts));

function videoSlide(id, eb, t, line, file, n) {
  const s = pres.addSlide(); s.background = { color: INK };
  eyebrow(s, eb, ORANGEL, 2.7);
  T(s, t, { x: M, y: 3.05, w: W, h: 0.65, fontFace: H, bold: true, fontSize: 32, color: PAPER });
  T(s, line, { x: M, y: 4.25, w: W, h: 0.5, fontSize: 22, color: SOFTD });
  const p = path.join(VID, file);
  if (fs.existsSync(p)) {
    s.addMedia({ type: 'video', path: p, x: 0, y: 0, w: SW, h: SH });
  } else {
    s.addShape(pres.shapes.RECTANGLE, { x: 0.3, y: 0.3, w: SW - 0.6, h: SH - 0.6, fill: { type: 'none' }, line: { color: ORANGEL, width: 1.5, dashType: 'dash' } });
    T(s, `VIDEO ${n} GOES HERE: put ${file} in slides/videos/ and rebuild, or Insert › Video › This Device, full slide, start automatically, muted. Then delete this box.`,
      { x: 0.55, y: 6.55, w: SW - 1.1, h: 0.55, fontSize: 12, color: ORANGEL });
  }
  s.addNotes(notes(id));
  return s;
}

// 1 · cover
let s = pres.addSlide(); s.background = { color: INK };
eyebrow(s, 'Edurism · AI on Campus · hackaTUM 2026', ORANGEL);
T(s, [{ text: 'Is it the ' }, { text: 'maths', options: { color: BLUEL } }, { text: ',', options: { breakLine: true } }, { text: 'or the ' }, { text: 'English', options: { color: ORANGEL } }, { text: '?' }],
  { x: M, y: 1.0, w: W, h: 1.9, fontFace: H, bold: true, fontSize: 48, color: PAPER });
T(s, 'Edurism asks the same question in your own language — and finds out in about ten questions.', { x: M, y: 3.15, w: W, h: 0.9, fontSize: 22, color: SOFTD });
T(s, 'Aditya · Daniel · Furkan · Jesus', { x: M, y: 6.6, w: W, h: 0.3, fontSize: 12, color: SOFTD });
s.addNotes(notes('cover'));

// 2 · the problem is real
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Why it matters at TUM', BLUET); title(s, 'The problem is real');
const cw2 = (W - 0.22) / 2, ch2 = 1.95;
[['45%', 'of TUM’s students are international', GREY, INK],
 ['10–15%', 'lower scores on the same maths test, taken in a second language', ORANGE, ORANGET],
 ['4,500+', 'international students surveyed: language and the first semesters are the critical points', ORANGE, INK],
 ['1,000+', 'students in one TUM intro lecture: far too many to diagnose one by one', GREY, INK]].forEach(([n, l, ec, nc], i) => {
  const x = M + (i % 2) * (cw2 + 0.22), y = 1.95 + Math.floor(i / 2) * (ch2 + 0.22);
  card(s, x, y, cw2, ch2); edge(s, x, y, ch2, ec);
  T(s, n, { x: x + 0.35, y: y + 0.22, w: cw2 - 0.6, h: 0.75, fontFace: H, bold: true, fontSize: 40, color: nc });
  T(s, l, { x: x + 0.35, y: y + 1.0, w: cw2 - 0.6, h: 0.8, fontSize: 16, color: INK });
});
source(s, 'Sources: TUM in figures, winter 2025/26 · Neville-Barton & Barton, TLRI, New Zealand · SeSaBa study (DAAD, IHF Bayern, FernUniversität in Hagen) · TUM press release, 17 Jul 2024');
s.addNotes(notes('problem'));

// 3, 4 · demo videos
videoSlide('demo-language', 'Demo · Student 1', 'When it’s the English', 'Wrong in English. The same maths, asked again in Spanish.', 'Reply-demo-1-language.mp4', 1);
videoSlide('demo-maths', 'Demo · Student 2', 'When it is the maths', 'Wrong in English, and wrong in Spanish too.', 'Reply-demo-2-maths.mp4', 2);

// 5 · how it decides
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Under the hood', BLUET); title(s, 'It never answers. It asks.');
const pw = (W - 0.6) / 2;
[[M, 'Where did it break?', 'A concept on the map of prerequisites — or nowhere.', BLUE], [M + pw + 0.6, 'Is language in the way?', 'Yes or no: the same question, asked in your own language.', ORANGE]].forEach(([x, h, b, c]) => {
  card(s, x, 1.9, pw, 1.3); edge(s, x, 1.9, 1.3, c);
  T(s, h, { x: x + 0.35, y: 2.02, w: pw - 0.6, h: 0.45, fontFace: H, bold: true, fontSize: 20, color: INK });
  T(s, b, { x: x + 0.35, y: 2.5, w: pw - 0.6, h: 0.6, fontSize: 15 });
});
T(s, '×', { x: M + pw, y: 2.25, w: 0.6, h: 0.6, fontFace: H, bold: true, fontSize: 28, color: INK, align: 'center' });
const sw = (W - 2 * 0.7) / 3;
[['1 · Ask', 'the question expected to rule out the most'], ['2 · Update', 'the odds of every pair, allowing for slips and lucky guesses'], ['3 · Stop', 'at 90% sure, or after 12 questions']].forEach(([h, b], i) => {
  const x = M + i * (sw + 0.7); card(s, x, 3.45, sw, 1.65);
  T(s, h, { x: x + 0.25, y: 3.6, w: sw - 0.5, h: 0.45, fontFace: H, bold: true, fontSize: 20, color: INK });
  T(s, b, { x: x + 0.25, y: 4.1, w: sw - 0.5, h: 0.9, fontSize: 15 });
  if (i < 2) arrow(s, x + sw + 0.15, 4.12);
});
band(s, 5.4, 0.95, 'AI works around the diagnosis, not inside it: it reads the problem you type, once, to find where to start, and it translates the questions. Code checks every output. The diagnosis makes no language-model calls.', 15);
s.addNotes(notes('how'));

// 6 · why a normal test can't
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Why a normal test can’t do this', BLUET); title(s, 'A fixed test still gets it wrong');
s.addChart(pres.charts.BAR, [{ name: 'Full diagnosis correct', labels: ['Edurism · 10.6 questions', 'Fixed test · all 32 questions', 'Walking back one step at a time · 6.7 questions'], values: [82.2, 81.6, 39.2] }], {
  x: M, y: 1.85, w: 7.4, h: 4.3, barDir: 'bar', varyColors: true, chartColors: [BLUE, GREY, GREY],
  showTitle: true, title: 'Full diagnosis correct · 1,000 simulated students, 30% with a language barrier', titleFontFace: '+mn-lt', titleFontSize: 13, titleColor: INK,
  showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0.0"%"', dataLabelFontFace: '+mn-lt', dataLabelFontSize: 14, dataLabelColor: INK,
  catAxisLabelFontFace: '+mn-lt', catAxisLabelFontSize: 12, catAxisLabelColor: INK, catAxisOrientation: 'maxMin',
  valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { style: 'none' }, catGridLine: { style: 'none' }, showLegend: false, barGapWidthPct: 60 });
const cx = M + 8.0;
T(s, 'Students whose only problem was language, labelled “bad at maths”', { x: cx, y: 1.9, w: 3.6, h: 0.8, fontSize: 16, bold: true, color: INK });
T(s, '15.4%', { x: cx, y: 2.8, w: 3.6, h: 0.8, fontFace: H, bold: true, fontSize: 48, color: INK });
T(s, 'Fixed test, all 32 questions', { x: cx, y: 3.6, w: 3.6, h: 0.3, fontSize: 12 });
T(s, '0%', { x: cx, y: 4.1, w: 3.6, h: 0.8, fontFace: H, bold: true, fontSize: 48, color: BLUET });
T(s, 'Edurism', { x: cx, y: 4.9, w: 3.6, h: 0.3, fontSize: 12 });
source(s, 'Our simulation · answer noise deliberately misspecified · the language-only group is small · not yet tested with real students', 6.85);
s.addNotes(notes('proof'));

// 7 · close
s = pres.addSlide(); s.background = { color: HARBOR };
eyebrow(s, 'Edurism', PAPER);
T(s, 'Is it the maths, or the language? Edurism finds out in about ten questions.', { x: M, y: 0.95, w: 9.3, h: 1.4, fontFace: H, bold: true, fontSize: 32, color: PAPER });
const ccw = (9.3 - 0.56) / 3;
[['Who it’s for', 'Any exercise on the map\nAny language, on your phone\nNo account, no data stored'], ['Not yet', 'Students weak in both languages\nTwo gaps at once\nTopics off the map: it says so'], ['Not only maths', 'Any skill with prerequisites: a failed deployment can be Docker, networking — or the English in the docs']].forEach(([h, b], i) => {
  const x = M + i * (ccw + 0.28);
  s.addShape(pres.shapes.RECTANGLE, { x, y: 2.62, w: ccw, h: 0.03, fill: { color: PAPER }, line: { color: PAPER } });
  T(s, h, { x, y: 2.78, w: ccw, h: 0.4, fontFace: H, bold: true, fontSize: 18, color: PAPER });
  T(s, b, { x, y: 3.22, w: ccw, h: 1.3, fontSize: 14, color: PAPER });
});
T(s, 'Next: a pilot in a TUM maths prep course, checked against tutors’ judgement.', { x: M, y: 4.62, w: 9.3, h: 0.4, fontSize: 16, bold: true, color: PAPER });
card(s, SW - M - 1.72, 4.5, 1.72, 1.72, PAPER);
T(s, 'QR code\n[app URL]', { x: SW - M - 1.72, y: 5.1, w: 1.72, h: 0.6, fontSize: 12, color: INK, align: 'center' });
T(s, 'Try it now', { x: SW - M - 1.72, y: 6.3, w: 1.72, h: 0.3, fontSize: 14, bold: true, color: PAPER, align: 'center' });
T(s, 'Aditya · Daniel · Furkan · Jesus · Thank you', { x: M, y: 6.6, w: 6, h: 0.3, fontSize: 12, color: PAPER });
s.addNotes(notes('close'));

// 8 · B1 hypotheses
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · The engine (1/3)', BLUET); title(s, 'Every explanation, weighed at once');
T(s, [{ text: 'A hypothesis is a pair: ' }, { text: 'where the knowledge broke', options: { bold: true, color: INK } }, { text: ' (any concept below the failed exercise, or nowhere) and ' }, { text: 'whether language is in the way', options: { bold: true, color: INK } }, { text: '.' }],
  { x: M, y: 1.95, w: 5.4, h: 1.2, fontSize: 16 });
T(s, 'One exercise gives a few dozen pairs. They start equally likely, and every answer updates all of them with Bayes’ rule.', { x: M, y: 3.25, w: 5.4, h: 1.0, fontSize: 16 });
card(s, M, 4.45, 5.4, 0.75);
T(s, 'P(pair | answer) ∝ P(answer | pair) × P(pair)', { x: M + 0.25, y: 4.62, w: 5.0, h: 0.45, fontFace: H, fontSize: 16, color: INK });
const gx = M + 6.0, lw = 2.3, cw8 = 1.35, rh = 0.45;
T(s, 'Where it broke', { x: gx, y: 1.95, w: lw, h: 0.3, fontSize: 12, bold: true, color: INK });
T(s, 'Language: no', { x: gx + lw + 0.1, y: 1.95, w: cw8, h: 0.3, fontSize: 12, bold: true, color: INK });
T(s, 'Language: yes', { x: gx + lw + 0.2 + cw8, y: 1.95, w: cw8, h: 0.3, fontSize: 12, bold: true, color: INK });
['Quotient rule', 'Algebraic fractions', 'Adding fractions', '… every concept below', 'Nowhere: no maths gap'].forEach((r, i) => {
  const y = 2.35 + i * (rh + 0.08);
  T(s, r, { x: gx, y: y + 0.1, w: lw, h: 0.3, fontSize: 13, color: INK });
  const noWin = i === 2, yesWin = i === 4;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: gx + lw + 0.1, y, w: cw8, h: rh, rectRadius: 0.05, fill: { color: noWin ? BLUE : CARD }, line: { color: noWin ? BLUE : CARD } });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: gx + lw + 0.2 + cw8, y, w: cw8, h: rh, rectRadius: 0.05, fill: { color: yesWin ? ORANGE : CARD }, line: { color: ORANGE, width: 1.25 } });
  if (noWin) T(s, 'Student 2', { x: gx + lw + 0.1, y: y + 0.1, w: cw8, h: 0.3, fontSize: 12, bold: true, color: PAPER, align: 'center' });
  if (yesWin) T(s, 'Student 1', { x: gx + lw + 0.2 + cw8, y: y + 0.1, w: cw8, h: 0.3, fontSize: 12, bold: true, color: PAPER, align: 'center' });
});
s.addNotes(notes('backup-hypotheses'));

// 9 · B2 answer model
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · The engine (2/3)', BLUET); title(s, 'How likely is a right answer?');
table(s, [['If the student…', 'asked in the class language', 'asked in their own language'],
  ['hasn’t mastered the concept', '8%', '8%'], ['has mastered it, but language is in the way', '30%', '90%'], ['has mastered it, no language problem', '90%', '90%']],
  { right: [], center: [1, 2], opts: { y: 1.95, w: W, colW: [W * 0.46, W * 0.27, W * 0.27], fontSize: 16 } });
T(s, '8% is a lucky guess; 90% leaves room for a 10% careless slip. Answers are numbers or fractions, so guessing rarely works.', { x: M, y: 4.05, w: W, h: 0.7, fontSize: 16 });
band(s, 4.95, 0.9, 'Wrong in English, right in Spanish: “language in the way” becomes 7 times more likely than a slip, and about 8½ times more likely than a gap in the maths.');
source(s, 'These rates are assumptions. The benchmark tests the engine against simulated students whose rates are deliberately different (backup B4).', 6.85);
s.addNotes(notes('backup-answer-model'));

// 10 · B3 next question
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · The engine (3/3)', BLUET); title(s, 'Which question next?');
card(s, M, 1.9, W, 0.75);
T(s, 'Expected information gain = H(now) − Σ P(answer) · H(after that answer)', { x: M + 0.25, y: 2.07, w: W - 0.5, h: 0.45, fontFace: H, fontSize: 20, color: INK });
T(s, [
  { text: 'Every candidate question is scored', options: { bold: true, color: INK } }, { text: ', in both languages, by how much it is expected to shrink the uncertainty. The best one is asked.', options: { breakLine: true } },
  { text: 'Two behaviours come out of this one rule: ', options: { bold: true, color: INK } }, { text: 'halving the map (it asks in the middle of the remaining suspects) and the language check (the same question in your language, while language is still in doubt).', options: { breakLine: true } },
  { text: 'It stops', options: { bold: true, color: INK } }, { text: ' at 90% confidence or after 12 questions. Same answers, same diagnosis: ties are broken with a fixed seed.', options: { breakLine: true } },
  { text: 'It runs in the browser', options: { bold: true, color: INK } }, { text: ' (TypeScript). A Python reference engine must give identical results on 20 fixed test cases.' }],
  { x: M, y: 2.95, w: W, h: 3.4, fontSize: 16, paraSpaceAfter: 10 });
s.addNotes(notes('backup-next-question'));

// 11 · B4 benchmark
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · How we tested it', BLUET); title(s, 'The full benchmark');
table(s, [['Strategy', 'Full diagnosis', 'Root concept', 'Language part', 'Questions', 'Language-only labelled “bad at maths”'],
  ['One gap per student', '', '', '', '', ''],
  ['Edurism', '82.2%', '92.6%', '87.8%', '10.6', '0%'], ['Fixed test, 2 questions per concept', '81.6%', '86.6%', '94.2%', '32', '15.4%'],
  ['Gap-finder without a language check', '62.3%', '68.4%', '65.4%', '8.8', '100%'], ['Walking back one step at a time', '39.2%', '42.1%', '65.4%', '6.7', '100%'],
  ['Stress test: 25% with a second gap', '', '', '', '', ''],
  ['Edurism', '71.2%', '85.1%', '81.5%', '10.8', '6.2%'], ['Fixed test, 2 questions per concept', '77.3%', '83.8%', '92.4%', '32', '6.2%'],
  ['Gap-finder without a language check', '57.5%', '61.9%', '67.7%', '9.3', '100%'], ['Walking back one step at a time', '45.3%', '48.2%', '67.7%', '6.6', '100%']],
  { right: [1, 2, 3, 4, 5], opts: { y: 1.8, w: W, colW: [W * 0.34, W * 0.13, W * 0.13, W * 0.13, W * 0.11, W * 0.16] } }, [1, 6], [2, 7]);
source(s, '1,000 simulated students, seed 2026, 30% with a language barrier. The engine assumes slip 10%, guess 8%, 30% right under a barrier; the students draw slip 5–15%, guess 3–12%, 15–45%. Stress test: right if either gap is found. Reference engine: re-run with the app’s engine before the pitch.', 6.6);
s.addNotes(notes('backup-benchmark'));

// 12 · B5 lean AI
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · Lean AI', BLUET); title(s, 'AI where it’s needed, and nowhere else');
table(s, [['Task', 'Done by', 'Why'],
  ['Draft the map of concepts', 'Our team, by hand (for a new course, a language model drafts it and a person reviews it)', 'A wrong map means a wrong diagnosis'],
  ['Write the questions', 'Our team [confirm after the content freeze]; code checks every answer', 'The answer must be exact'],
  ['Translate a question', 'A language model, once per question and language; checked, then cached', 'Any language, paid for once'],
  ['Read the problem you type', 'A language model, once per session; code checks it picks an exercise we have', 'Any wording, any language; says so when it finds no topic'],
  ['Choose the next question', 'The probability engine, no language model', 'Exact, explainable, instant, offline'],
  ['Check an answer', 'Code: an exact number match', 'No model needed']],
  { right: [], opts: { y: 1.7, w: W, colW: [W * 0.26, W * 0.40, W * 0.34], fontSize: 12 } }, [], [5, 6]);
band(s, 5.2, 0.85, 'A language model choosing the questions itself, on the same 20 simulated students: full diagnosis right 40%, Edurism 75% · 10.8 model calls vs 0 · 13.7 s vs 12 ms · USD 0.0017 vs 0 per diagnosis.', 15);
source(s, 'Claude Haiku 5.5 on Amazon Bedrock, n = 20 (wide intervals), prices checked 28 Nov 2026 · backend/benchmark/results/comparison.md · lower cost alone isn’t proof of lower environmental impact: calls and tokens are proxies.', 6.75);
s.addNotes(notes('backup-lean-ai'));

// 13 · B6 architecture
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Backup · Architecture and data', BLUET); title(s, 'How it’s built');
const bw = (W - 3 * 0.7) / 4;
[['In the browser', 'React app, the diagnosis engine (TypeScript) and the questions. The diagnosis needs no server.', BLUE],
 ['API', 'FastAPI on AWS Lambda. Reads a typed problem once (POST /intake), and translates new languages.', null],
 ['Amazon Bedrock', 'EU inference profile, called from Ireland. Reads an exercise once; translates a question once; code checks both.', ORANGE],
 ['DynamoDB', 'Stores each checked translation, so it’s paid for once.', null]].forEach(([h, b, c], i) => {
  const x = M + i * (bw + 0.7); card(s, x, 1.95, bw, 2.2);
  if (c) s.addShape(pres.shapes.RECTANGLE, { x, y: 1.95, w: bw, h: 0.07, fill: { color: c }, line: { color: c } });
  T(s, h, { x: x + 0.2, y: 2.15, w: bw - 0.4, h: 0.45, fontFace: H, bold: true, fontSize: 17, color: INK });
  T(s, b, { x: x + 0.2, y: 2.95, w: bw - 0.4, h: 1.1, fontSize: 13 });
  if (i < 3) arrow(s, x + bw + 0.15, 2.9);
});
band(s, 4.5, 0.8, 'No accounts · no names · answers never leave the browser · only the typed problem and question text go to the model');
source(s, 'Hosting: S3 + CloudFront · API: Lambda + HTTP API in eu-west-1 · a Python reference engine with a parity test against the TypeScript one', 6.85);
s.addNotes(notes('backup-architecture'));

// 14 · run of show
s = pres.addSlide(); s.background = { color: PAPER };
eyebrow(s, 'Team only · not presented', BLUET); title(s, 'Run of show');
table(s, [['Time', 'Block', 'On screen', 'Key line'],
  ['0:00–0:17', 'Your story', 'Slide 1', '“Is it the maths, or the English?”'],
  ['0:22–0:50', 'The problem is real', 'Slide 2', '45% · same test, 10–15% lower · language is a critical point'],
  ['0:50–1:22', 'Student 1: language', 'Slide 3, video 1', 'Wrong in English, right in Spanish: “it’s the English”'],
  ['1:22–1:37', 'Student 2: maths', 'Slide 4, video 2', 'Wrong in both: adding fractions, the way back'],
  ['1:37–2:00', 'How it decides', 'Slide 5', 'It never answers, it asks; AI around, not inside'],
  ['2:00–2:15', 'Why a normal test can’t', 'Slide 6', 'About 1 in 7 vs none, with a third of the questions'],
  ['2:15–2:45', 'Close', 'Slide 7', 'Who it’s for · not yet · not only maths · the line'],
  ['2:45–3:00', 'Buffer', 'Slide 7', 'The clock turns orange at 2:30'],
  ['Q&A', 'Questions', 'Slide 7, backup 8–13', 'Owners in this slide’s notes']],
  { right: [], opts: { y: 1.85, w: W, colW: [1.6, 2.4, 2.0, W - 6.0] } });
s.addNotes(notes('run-of-show'));

pres.writeFile({ fileName: OUT }).then(() => console.log('written', OUT));
