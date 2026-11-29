import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
// The real v2 content pack (content/content.json), not a fixture.
import fixtureJson from '../../../content/content.json';
import { ContentProvider } from '../content/ContentProvider';
import { parseContent } from '../content/load';
import { createEngine } from '../engine';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider, type SessionState } from '../state/session';
import Repair from './Repair';
import Result from './Result';
import Retry from './Retry';
import Words from './Words';

// These flow tests script their answers for the mock engine; pin it (the real engine is the default).
vi.mock('../engine', async () => ({ createEngine: (await import('../engine/mock')).createEngine }));

const content = parseContent(fixtureJson).content;

function Where() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

/** Runs the mock engine like the diagnosis screen does and stores the session. */
function seedSession(
  entryId: string,
  thinkLang: string,
  answerFor: (lang: 'class' | 'think') => boolean,
) {
  const engine = createEngine(content, { entryId, thinkLang, classLang: 'de', seed: 2026 });
  const answers: SessionState['answers'] = [];
  for (let ask = engine.next(); ask !== null; ask = engine.next()) {
    const correct = answerFor(ask.lang);
    engine.answer(ask, correct);
    answers.push({ ask, raw: correct ? 'ok' : 'x', correct });
  }
  const state: SessionState = {
    thinkLang,
    classLang: 'de',
    entryId,
    seed: 2026,
    answers,
    diagnosis: engine.result(),
    reflection: 'not_sure',
    repairStep: 0,
  };
  window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));
}

function renderAt(path: string, lang = 'en') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nProvider lang={lang}>
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/start" element={<p>start</p>} />
              <Route path="/result" element={<Result />} />
              <Route path="/repair" element={<Repair />} />
              <Route path="/words" element={<Words />} />
              <Route path="/retry" element={<Retry />} />
            </Routes>
            <Where />
          </SessionProvider>
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

function submitAnswer(value: string, index = 0) {
  const input = screen.getAllByRole('textbox')[index];
  if (!input) throw new Error('missing input');
  fireEvent.change(input, { target: { value } });
  const form = input.closest('form');
  if (!form) throw new Error('missing form');
  fireEvent.submit(form);
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(fixtureJson))));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('screens part 2 (real v2 content)', () => {
  it('concept gap: coloured map → official statement → one new question → retry', async () => {
    seedSession('entry_linear_eq', 'tr', () => false);
    const asked = new Set(
      (
        JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}') as SessionState
      ).answers.map((a) => a.ask.questionId),
    );
    renderAt('/result');

    const summary = await screen.findByTestId('result-summary');
    expect(summary).toHaveTextContent(/^Your next step: /);
    // Every asked concept was answered wrong: red with ✗, never colour alone.
    const svg = screen.getByTestId('concept-map-svg');
    expect(svg.querySelectorAll('[data-status="wrong"]').length).toBeGreaterThan(0);
    expect(svg.querySelectorAll('[data-status="untested"]').length).toBeGreaterThan(0);
    expect(svg.querySelectorAll('[data-root="true"]')).toHaveLength(1);
    const srList = screen.getByRole('list', { name: /Concept map/ });
    expect(srList).toHaveTextContent('Practise this: some answers not right yet');
    expect(srList).toHaveTextContent('Your next step');
    // Full names and the official description are one click away.
    expect(
      screen.getByTestId('concept-details').querySelectorAll('details:not([data-source-details])')
        .length,
    ).toBe(svg.querySelectorAll('[data-concept]').length);

    fireEvent.click(screen.getByRole('link', { name: 'Go to your next step' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/repair');

    // Official statement in the think language (machine: labelled), English one click away.
    const statement = screen.getByTestId('official-statement');
    expect(statement).toHaveTextContent('Official standard (Common Core)');
    expect(statement).toHaveTextContent('auto-translated');
    expect(statement.querySelector('blockquote')).toHaveAttribute('lang', 'tr');
    fireEvent.click(screen.getByRole('button', { name: 'Show the English original' }));
    expect(statement.querySelector('blockquote')).toHaveAttribute('lang', 'en');

    // One new practice question from the gap concept, not asked during the diagnosis.
    const practice = screen.getByTestId('repair-practice');
    const qid = practice.getAttribute('data-question') ?? '';
    const q = content.questions.find((x) => x.id === qid);
    if (!q) throw new Error('no practice question');
    expect(asked.has(qid)).toBe(false);
    expect(practice).toHaveTextContent('Source:');
    submitAnswer(q.answer);
    expect(screen.getByText('Correct!')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('link', { name: 'Try the original exercise' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/retry');

    // Graded against the entry's own answer (8), not some question's.
    submitAnswer('-4/3');
    expect(screen.getByText(/Not yet. Try once more/)).toBeInTheDocument();
    expect(screen.queryByText(/behind/)).toBeNull();
    submitAnswer('8');
    expect(screen.getByRole('heading', { name: 'You solved it!' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Start over' }));
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}')).toMatchObject({
      entryId: null,
      diagnosis: null,
    });
  });

  it('labels machine-translated concept names on the result (German UI)', async () => {
    seedSession('entry_linear_eq', 'de', () => false);
    renderAt('/result', 'de');
    await screen.findByTestId('result-summary');
    expect(screen.getByText('Dieser Name ist automatisch übersetzt.')).toBeInTheDocument();
    expect(document.querySelector('[data-legend="auto"]')).toHaveTextContent(
      'Namen der Konzepte: automatisch übersetzt',
    );
  });

  it.each([
    ['entry_cond_prob', '1/6', '14/31'],
    ['entry_linear_eq', '-4/3', '8'],
    ['entry_area_rect', '40', '768'],
  ])('%s: the retry is graded against entry.answer', async (entryId, wrong, right) => {
    seedSession(entryId, 'en', () => false);
    renderAt('/retry');
    await screen.findByRole('heading', { name: /try it again/ });
    // Mixed-number or thousands-shaped input is unreadable, never "wrong".
    // Spaces inside a plain number are still removed ("7 6 8" reads as 768, same in Python).
    for (const odd of ['1 4/31', '1,200', '1 1/2']) {
      submitAnswer(odd);
      expect(screen.getByText(/I couldn't read that/)).toBeInTheDocument();
      expect(screen.queryByText(/Not yet/)).toBeNull();
    }
    submitAnswer(wrong);
    expect(screen.getByText(/Not yet/)).toHaveAttribute('data-try', '1');
    // A second wrong answer is a new message, so screen readers announce it again.
    submitAnswer(wrong);
    expect(screen.getByText(/Not yet/)).toHaveAttribute('data-try', '2');
    submitAnswer(right);
    expect(screen.getByRole('heading', { name: 'You solved it!' })).toBeInTheDocument();
  });

  it('language barrier: badge on the map → blocking words incl. entry terms → retry in German', async () => {
    seedSession('entry_area_rect', 'tr', (lang) => lang === 'think');
    renderAt('/result');

    expect(await screen.findByTestId('result-summary')).toHaveTextContent(
      'The language got in the way.',
    );
    expect(screen.getAllByTestId('language-badge').length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole('link', { name: 'See the words' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/words');

    // "width" only occurs on the entry: it must be listed too.
    const entry = content.entries.find((e) => e.id === 'entry_area_rect');
    const width = entry?.key_terms?.find((kt) => kt.id === 'width');
    if (!width?.text.de || !width.text.tr) throw new Error('no width term');
    expect(screen.getByRole('heading', { name: width.text.de })).toBeInTheDocument();
    expect(screen.getAllByText(width.text.tr)[0]).toHaveAttribute('lang', 'tr');
    // The German and Turkish words are machine translations: labelled.
    expect(screen.getAllByText('auto-translated').length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole('link', { name: 'Try again in German' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/retry');
    expect(screen.getByTestId('source-credit')).toHaveTextContent('GSM8K');
  });

  it('shows no next step when no question could be asked', async () => {
    const engine = createEngine(content, {
      entryId: 'entry_area_rect',
      thinkLang: 'de',
      classLang: 'de',
      seed: 2026,
    });
    const state: SessionState = {
      thinkLang: 'de',
      classLang: 'de',
      entryId: 'entry_area_rect',
      seed: 2026,
      answers: [],
      diagnosis: { ...engine.result(), outcome: 'unknown', root: null, mastered: [] },
      reflection: 'not_sure',
      repairStep: 0,
    };
    window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));
    renderAt('/result');
    expect(await screen.findByTestId('result-summary')).toHaveTextContent(
      "We couldn't check this yet.",
    );
    expect(document.body.textContent).not.toMatch(/next step/i);
    expect(screen.queryByText(/Start your steps|See the words|Try the exercise again/)).toBeNull();
    expect(screen.queryByText(/How sure Edurism is/)).toBeNull();
    expect(screen.getByRole('link', { name: 'Go to the start' })).toBeInTheDocument();
  });

  it('asks for an exercise first when there is no result', async () => {
    renderAt('/result');
    expect(await screen.findByText(/There is no result yet/)).toBeInTheDocument();
  });

  it.each(['/repair', '/words', '/retry'])(
    '%s offers no next step without a result or after an unknown one',
    async (path) => {
      // No diagnosis at all (direct navigation).
      const first = renderAt(path);
      expect(await screen.findByTestId('no-next-step')).toHaveTextContent(/There is no result yet/);
      expect(screen.getByRole('link', { name: 'Go to the start' })).toHaveAttribute(
        'href',
        '/start',
      );
      first.unmount();

      // 'unknown': nothing could be asked.
      seedSession('entry_area_rect', 'de', () => false);
      const stored = JSON.parse(
        window.sessionStorage.getItem('edurism.session.v2') ?? '{}',
      ) as SessionState;
      if (!stored.diagnosis) throw new Error('no diagnosis');
      stored.answers = [];
      stored.diagnosis = { ...stored.diagnosis, outcome: 'unknown', root: null, mastered: [] };
      window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(stored));
      renderAt(path);
      expect(await screen.findByTestId('no-next-step')).toHaveTextContent(
        "We couldn't check this yet.",
      );
      expect(screen.queryByRole('textbox')).toBeNull();
      expect(document.body.textContent).not.toMatch(/next step/i);
    },
  );
});
