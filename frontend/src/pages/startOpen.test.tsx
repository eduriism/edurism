import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import bankJson from '../content/fixture/bank.json';
import graphJson from '../content/fixture/graph.json';
import { ContentProvider } from '../content/ContentProvider';
import { clearBankCache, GRAPH_URL } from '../content/graph';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider } from '../state/session';
import Exercise from './Exercise';
import Start from './Start';

const bank = bankJson as Record<string, unknown>;

function Where() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

function renderApp() {
  return render(
    <MemoryRouter initialEntries={['/start']}>
      <I18nProvider lang="en">
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/start" element={<Start />} />
              <Route path="/exercise" element={<Exercise />} />
            </Routes>
            <Where />
          </SessionProvider>
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

let intakeReply: unknown = null;
let brokenBank = false;
const calls: string[] = [];

function fakeFetch(input: string, init?: RequestInit): Promise<Response> {
  calls.push(input);
  if (input === GRAPH_URL) return Promise.resolve(new Response(JSON.stringify(graphJson)));
  const m = /content\/bank\/([^/]+)\.json$/.exec(input);
  if (m && brokenBank) return Promise.resolve(new Response('<!doctype html>'));
  if (m) {
    const file = bank[decodeURIComponent(m[1] ?? '')];
    return Promise.resolve(
      file ? new Response(JSON.stringify(file)) : new Response('', { status: 404 }),
    );
  }
  if (input === 'https://api.test/intake') {
    expect(init?.method).toBe('POST');
    return Promise.resolve(
      intakeReply === null
        ? new Response('', { status: 503 })
        : new Response(JSON.stringify(intakeReply)),
    );
  }
  return Promise.resolve(new Response('', { status: 404 }));
}

async function chooseLanguages() {
  const [think] = await screen.findAllByRole('combobox');
  if (!think) throw new Error('no combobox');
  fireEvent.change(think, { target: { value: 'engl' } });
  fireEvent.keyDown(think, { key: 'Enter' });
}

function typeProblem(text: string) {
  fireEvent.change(
    screen.getByRole('textbox', {
      name: 'What did you get wrong, or what are you struggling with?',
    }),
    { target: { value: text } },
  );
}

// (Not getByRole by name: jsdom can't compute styles inside the KaTeX example chips.)
function submit() {
  const button = document.querySelector('button[type="submit"]');
  if (!button) throw new Error('no submit button');
  fireEvent.click(button);
}

const placed = (over: Record<string, unknown>) => ({
  status: 'ok',
  concept_id: 'nf_add',
  area_id: 'school_nf',
  level: 'school',
  confidence: 'high',
  suspects: ['nf_common'],
  alternatives: [],
  ...over,
});

beforeEach(() => {
  window.sessionStorage.clear();
  clearBankCache();
  calls.length = 0;
  intakeReply = null;
  brokenBank = false;
  vi.stubEnv('VITE_API_BASE_URL', 'https://api.test');
  vi.stubGlobal('fetch', fakeFetch);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('start screen with the concept graph (v3)', () => {
  it('places the problem, waits for confirmation, then starts on a bank exercise', async () => {
    intakeReply = placed({});
    renderApp();
    await chooseLanguages();
    typeProblem('2/3 + 1/4, I wrote 3/7');
    submit();
    const card = await screen.findByTestId('placement');
    expect(card).toHaveTextContent('This is about: Add fractions with unlike denominators');
    expect(card).toHaveTextContent('School · Fractions');
    // Never starts by itself.
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
    fireEvent.click(within(card).getByText('Yes, start here'));
    await waitFor(() => {
      expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    });
    expect(screen.getByText('2/3 + 1/4, I wrote 3/7')).toBeInTheDocument();
    const stored = JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}') as {
      entryId: string;
    };
    expect(stored).toMatchObject({ start: { concept: 'nf_add', suspects: ['nf_common'] } });
    expect(stored.entryId).toMatch(/^entry__nf_add__g\d$/);
    // Only the selected concepts' banks are fetched (not the uncovered nf_mixed).
    expect(calls.filter((u) => u.includes('/bank/')).sort()).toEqual([
      '/content/bank/nf_add.json',
      '/content/bank/nf_common.json',
      '/content/bank/nf_equiv.json',
    ]);
  });

  it('says so and lets the learner try again when the exercises cannot be loaded', async () => {
    intakeReply = placed({});
    brokenBank = true;
    renderApp();
    await chooseLanguages();
    typeProblem('2/3 + 1/4');
    submit();
    const card = await screen.findByTestId('placement');
    fireEvent.click(within(card).getByText('Yes, start here'));
    expect(
      await screen.findByText(/We couldn't load the exercises for this step/),
    ).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
    // Not stuck: the button works again, and a retry succeeds once the files are back.
    brokenBank = false;
    clearBankCache();
    fireEvent.click(within(card).getByText('Yes, start here'));
    await waitFor(() => {
      expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    });
  });

  it('says honestly when the problem belongs to a concept without exercises', async () => {
    intakeReply = placed({ status: 'not_covered', concept_id: 'nf_mixed', suspects: [] });
    renderApp();
    await chooseLanguages();
    typeProblem('1 1/2 + 2 3/4');
    submit();
    const card = await screen.findByTestId('placement');
    expect(card).toHaveTextContent(
      "This is about: Add mixed numbers. We don't have exercises for it yet",
    );
    expect(within(card).queryByText('Yes, start here')).toBeNull();
  });

  it('says when the text is not maths', async () => {
    intakeReply = placed({ status: 'not_math', concept_id: null, area_id: null, level: null });
    renderApp();
    await chooseLanguages();
    typeProblem('How do I bake bread?');
    submit();
    expect(await screen.findByTestId('placement')).toHaveTextContent(
      "This doesn't look like a maths problem",
    );
  });

  it('opens the map when intake is unavailable, and starts from a picked step', async () => {
    renderApp();
    await chooseLanguages();
    typeProblem('fractions');
    submit();
    expect(await screen.findByText("We couldn't read your problem just now")).toBeInTheDocument();
    const picker = screen.getByTestId('map-picker');
    expect(picker).toHaveAttribute('open');
    // Uncovered concepts are not offered.
    expect(picker.querySelector('[data-concept="nf_mixed"]')).toBeNull();
    const step = picker.querySelector('[data-concept="nf_common"]');
    if (!step) throw new Error('no step');
    fireEvent.click(step);
    await waitFor(() => {
      expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    });
    expect(document.querySelector('a[href="/diagnosis"]')).not.toBeNull();
  });

  it('fills the problem box from an example', async () => {
    renderApp();
    await chooseLanguages();
    const ex = document.querySelector('[data-example="ex_add"]');
    if (!ex) throw new Error('no example');
    fireEvent.click(ex);
    expect(
      screen.getByRole('textbox', {
        name: 'What did you get wrong, or what are you struggling with?',
      }),
    ).toHaveValue('What is $\\frac{2}{3} + \\frac{1}{4}$? I wrote $\\frac{3}{7}$.');
  });

  it('links the credits page instead of showing licence text on the start screen', async () => {
    renderApp();
    await chooseLanguages();
    expect(document.body.textContent).not.toContain('CC BY');
  });
});
