import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fixtureJson from '../content/fixture/content.json';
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
  window.sessionStorage.setItem('edurism.session.v1', JSON.stringify(state));
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nProvider lang="en">
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/" element={<p>start</p>} />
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

describe('screens part 2', () => {
  it('Leo: result → frac_add repair → retry → start over', async () => {
    seedSession('entry_derivative', 'en', () => false);
    renderAt('/result');

    expect(await screen.findByTestId('result-summary')).toHaveTextContent(
      'Your next step: Adding fractions.',
    );
    expect(screen.getByText(/You weren't sure/)).toBeInTheDocument();
    expect(screen.getByRole('list', { name: /Concept map/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('link', { name: 'Start your steps' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/repair');

    const repair = content.repairs.find((r) => r.concept === 'frac_add');
    if (!repair) throw new Error('no repair');
    const answers = new Map(content.questions.map((q) => [q.id, q.answer]));
    repair.steps.forEach((step, i) => {
      expect(screen.getByText(`Step ${i + 1} of ${repair.steps.length}`)).toBeInTheDocument();
      for (const id of step.exercises) submitAnswer(answers.get(id) ?? '');
      const last = i === repair.steps.length - 1;
      fireEvent.click(
        screen.getByRole('button', { name: last ? 'Try the original exercise' : 'Next step' }),
      );
    });
    expect(screen.getByTestId('path')).toHaveTextContent('/retry');

    submitAnswer('1');
    expect(screen.getByText(/Not yet, and that's okay/)).toBeInTheDocument();
    expect(screen.queryByText(/behind/)).toBeNull();
    submitAnswer('0,25');
    expect(screen.getByRole('heading', { name: 'You solved it!' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Start over' }));
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/$/);
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v1') ?? '{}')).toMatchObject({
      entryId: null,
      diagnosis: null,
    });
  });

  it('rectangle: result → blocking words with translations → retry in German', async () => {
    seedSession('entry_rectangle', 'tr', (lang) => lang === 'think');
    renderAt('/result');

    expect(await screen.findByTestId('result-summary')).toHaveTextContent(
      "It's not the math. It's the language.",
    );
    fireEvent.click(screen.getByRole('link', { name: 'See the words' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/words');

    expect(screen.getByRole('heading', { name: 'Quadratmeter' })).toBeInTheDocument();
    expect(screen.getByText('metrekare')).toHaveAttribute('lang', 'tr');
    fireEvent.click(screen.getByRole('link', { name: 'Try again in German' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/retry');

    expect(screen.getByText(/Beet ist 6 m lang/)).toBeInTheDocument();
    submitAnswer('24');
    expect(screen.getByRole('heading', { name: 'You solved it!' })).toBeInTheDocument();
  });

  it('shows no next step when no question could be asked', async () => {
    const engine = createEngine(content, {
      entryId: 'entry_derivative',
      thinkLang: 'fr',
      classLang: 'fr',
      seed: 2026,
    });
    const state: SessionState = {
      thinkLang: 'fr',
      classLang: 'fr',
      entryId: 'entry_derivative',
      seed: 2026,
      answers: [],
      diagnosis: { ...engine.result(), outcome: 'unknown', root: null, mastered: [] },
      reflection: 'not_sure',
      repairStep: 0,
    };
    window.sessionStorage.setItem('edurism.session.v1', JSON.stringify(state));
    renderAt('/result');
    expect(await screen.findByTestId('result-summary')).toHaveTextContent(
      "We couldn't check this yet.",
    );
    expect(document.body.textContent).not.toMatch(/next step/i);
    expect(screen.queryByText(/Start your steps|See the words|Try the exercise again/)).toBeNull();
    expect(screen.getByRole('link', { name: 'Go to the start' })).toBeInTheDocument();
  });

  it('asks for an exercise first when there is no result', async () => {
    renderAt('/result');
    expect(await screen.findByText(/There is no result yet/)).toBeInTheDocument();
  });
});
