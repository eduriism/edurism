// The v2 learner flow on v2-shaped content (fixture/content-v2.json: sourced items, three
// topics, no prepared repairs, no `mistakes`).
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fixtureV2 from '../content/fixture/content-v2.json';
import { ContentProvider } from '../content/ContentProvider';
import { parseContent } from '../content/load';
import type { Diagnosis } from '../engine/types';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider, type SessionState } from '../state/session';
import Exercise from './Exercise';
import { freshQuestion } from './flow';
import Onboarding from './Onboarding';
import Repair from './Repair';
import Result from './Result';
import Retry from './Retry';

const index = parseContent(fixtureV2);

function Where() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nProvider lang="en">
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/" element={<Onboarding />} />
              <Route path="/exercise" element={<Exercise />} />
              <Route path="/result" element={<Result />} />
              <Route path="/repair" element={<Repair />} />
              <Route path="/retry" element={<Retry />} />
            </Routes>
            <Where />
          </SessionProvider>
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

type Answers = SessionState['answers'];
const ans = (questionId: string, lang: 'class' | 'think', correct: boolean) => ({
  ask: { questionId, lang },
  raw: correct ? 'ok' : 'x',
  correct,
});

function seed(entryId: string, answers: Answers, d: Partial<Diagnosis>, thinkLang = 'en') {
  const diagnosis: Diagnosis = {
    outcome: 'concept',
    root: null,
    languageBarrier: false,
    confidence: 0.92,
    pLanguageBarrier: 0.1,
    mastered: [],
    blockingTermIds: [],
    questionsAsked: answers.length,
    ...d,
  };
  const state: SessionState = {
    thinkLang,
    classLang: 'de',
    entryId,
    seed: 2026,
    answers,
    diagnosis,
    reflection: 'not_sure',
    repairStep: 0,
  };
  window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));
}

function submitAnswer(value: string) {
  const input = screen.getAllByRole('textbox')[0];
  if (!input) throw new Error('missing input');
  fireEvent.change(input, { target: { value } });
  fireEvent.submit(input.closest('form') as HTMLFormElement);
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(fixtureV2))));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('v2 onboarding: "What do you find hard in maths?"', () => {
  it('suggests the closest covered topic (German synonym) and never starts on its own', async () => {
    renderAt('/');
    const search = await screen.findByRole('searchbox', { name: 'Search for a topic' });
    // Every covered topic is always listed as a button.
    expect(document.querySelectorAll('[data-entry]')).toHaveLength(3);
    fireEvent.change(search, { target: { value: 'Vierfeldertafel' } });
    const suggestion = screen.getByTestId('topic-suggestion');
    expect(suggestion).toHaveTextContent('Closest topic we cover: Conditional probability');
    expect(suggestion).toHaveTextContent('Is this what you need?');
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/$/);
    fireEvent.click(within(suggestion).getByRole('button', { name: 'Yes, choose this topic' }));
    expect(document.querySelector('[data-entry="entry_cond_prob"]')).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/$/);
  });

  it('shows the not-covered screen with the honest list of covered topics', async () => {
    renderAt('/');
    const search = await screen.findByRole('searchbox');
    fireEvent.change(search, { target: { value: 'derivatives' } });
    const notCovered = screen.getByTestId('not-covered');
    expect(
      within(notCovered).getByRole('heading', { name: "We don't cover this topic yet" }),
    ).toBeInTheDocument();
    expect(notCovered).toHaveTextContent('“derivatives”');
    expect(screen.queryByTestId('topic-suggestion')).toBeNull();
    const list = screen.getByRole('list', { name: 'All topics we cover' });
    expect(within(list).getAllByRole('button')).toHaveLength(3);
    expect(list).toHaveTextContent('Conditional probability');
    expect(list).toHaveTextContent('Solving linear equations');
    expect(list).toHaveTextContent('Area of rectangles (word problems)');
    // Never unrelated sums: no question text on this screen.
    expect(document.body.textContent).not.toContain('unit squares');
  });
});

describe('v2 exercise screen', () => {
  it('labels shipped machine text as auto-translated and credits the source', async () => {
    seed('entry_area_rect', [], {});
    window.sessionStorage.setItem(
      'edurism.session.v2',
      JSON.stringify({
        ...JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}'),
        diagnosis: null,
      }),
    );
    renderAt('/exercise');
    expect(await screen.findByText(/Ein Garten ist 8 m lang/)).toHaveAttribute('lang', 'de');
    expect(screen.getByText('auto-translated')).toBeInTheDocument();
    const credit = screen.getByTestId('source-credit');
    expect(credit).toHaveTextContent('Source: Edurism test fixture');
    expect(credit).toHaveTextContent('CC0');
    expect(credit).toHaveTextContent('auto-translated from English');
    expect(within(credit).getByRole('link')).toHaveAttribute(
      'href',
      'https://example.org/edurism-test-fixture',
    );
    // No `attempt` and no `mistakes` in v2: no failed answer is invented.
    expect(screen.queryByText('The answer that was given')).toBeNull();
  });
});

describe('v2 result flowchart', () => {
  it('colours concepts from the actual answers, marks the gap and the language badge', async () => {
    seed(
      'entry_area_rect',
      [
        ans('ccss_3_md_c_7_b_1', 'class', false),
        ans('ccss_3_md_c_7_b_1', 'think', true),
        ans('ccss_3_md_c_7_a_1', 'class', false),
        ans('ccss_3_md_c_6_1', 'class', true),
      ],
      { root: 'ccss_3_md_c_7_a' },
    );
    const { container } = renderAt('/result');
    await screen.findByTestId('result-summary');
    const node = (id: string) => container.querySelector(`svg [data-concept="${id}"]`);
    expect(node('ccss_3_md_c_6')).toHaveAttribute('data-status', 'correct');
    expect(node('ccss_3_md_c_7_a')).toHaveAttribute('data-status', 'wrong');
    expect(node('ccss_3_md_c_7_a')).toHaveAttribute('data-root', 'true');
    expect(node('ccss_3_md_c_7_b')).toHaveAttribute('data-status', 'wrong');
    expect(node('ccss_3_md_c_7_b')).toHaveAttribute('data-language', 'true');

    const list = screen.getByRole('list', { name: /Concept map/ });
    expect(list).toHaveTextContent(
      'Measure areas by counting unit squares: Asked: every answer right',
    );
    expect(list).toHaveTextContent('Your next step');

    // A click on a node opens its details with the full official statement and the credit.
    const target = node('ccss_3_md_c_7_a');
    if (!target) throw new Error('no node');
    fireEvent.click(target);
    const details = container.querySelector('details[data-concept="ccss_3_md_c_7_a"]');
    expect(details).toHaveAttribute('open');
    expect(details).toHaveTextContent('Official standard (Common Core) · 3.MD.C.7.a');
    expect(details).toHaveTextContent(
      'Find the area of a rectangle with whole-number side lengths',
    );
    expect(details).toHaveTextContent('CC BY 4.0');
  });
});

describe('v2 repair (no prepared repairs)', () => {
  it('shows the official statement, then a new question the diagnosis did not ask', async () => {
    seed(
      'entry_cond_prob',
      [ans('ccss_hss_cp_a_3_1', 'class', false), ans('ccss_7_sp_c_5_1', 'class', true)],
      { root: 'ccss_hss_cp_a_3' },
      'de',
    );
    renderAt('/repair');
    const statement = await screen.findByTestId('official-statement');
    // Think language German: the (machine) German statement, lang-tagged and labelled.
    expect(within(statement).getByText(/Die bedingte Wahrscheinlichkeit/)).toHaveAttribute(
      'lang',
      'de',
    );
    expect(statement).toHaveTextContent('auto-translated from English');
    fireEvent.click(within(statement).getByRole('button', { name: 'Show the English original' }));
    expect(within(statement).getByText(/Understand the conditional probability/)).toHaveAttribute(
      'lang',
      'en',
    );

    const practice = screen.getByTestId('repair-practice');
    expect(practice).toHaveAttribute('data-question', 'ccss_hss_cp_a_3_2');
    submitAnswer('1/2');
    expect(screen.getByText(/Not yet/)).toBeInTheDocument();
    submitAnswer('2/6');
    expect(screen.getByText('Correct!')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('link', { name: 'Try the original exercise' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/retry');
  });

  it('picks the practice question in the fallback order and never invents one', () => {
    const c = 'ccss_hss_cp_a_3';
    const ids = (a: Answers) => freshQuestion(index, c, a)?.id;
    // 1. Not asked at all.
    expect(ids([ans(`${c}_1`, 'class', false)])).toBe(`${c}_2`);
    // 2. Not asked in the class language.
    expect(
      ids([
        ans(`${c}_1`, 'class', true),
        ans(`${c}_2`, 'think', true),
        ans(`${c}_3`, 'class', true),
      ]),
    ).toBe(`${c}_2`);
    // 3. Answered wrong.
    expect(
      ids([
        ans(`${c}_1`, 'class', true),
        ans(`${c}_2`, 'class', true),
        ans(`${c}_3`, 'class', false),
      ]),
    ).toBe(`${c}_3`);
    // None left: undefined (the repair goes straight to the retry).
    expect(
      ids([
        ans(`${c}_1`, 'class', true),
        ans(`${c}_2`, 'class', true),
        ans(`${c}_3`, 'class', true),
      ]),
    ).toBeUndefined();
  });
});

describe('v2 retry', () => {
  it('grades the original problem against entry.answer, not a concept question', async () => {
    seed('entry_linear_eq', [ans('ccss_8_ee_c_7_b_1', 'class', false)], {
      root: 'ccss_8_ee_c_7_b',
    });
    renderAt('/retry');
    expect(await screen.findByText(/Löse/)).toHaveAttribute('lang', 'de');
    expect(screen.getByTestId('source-credit')).toHaveTextContent('Edurism test fixture');
    // 4 is the answer of the concept's first question; the entry's answer is 2.
    submitAnswer('4');
    expect(screen.getByText(/Not yet, and that's okay/)).toBeInTheDocument();
    submitAnswer('2');
    expect(screen.getByRole('heading', { name: 'You solved it!' })).toBeInTheDocument();
  });
});
