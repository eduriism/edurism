import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
// The real v2 content pack (content/content.json), not a fixture.
import fixture from '../../../content/content.json';
import { ContentProvider } from '../content/ContentProvider';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider } from '../state/session';
import Diagnosis from './Diagnosis';
import Exercise from './Exercise';
import Start from './Start';
import Reflect from './Reflect';

// These flow tests script their answers for the mock engine; pin it (the real engine is the default).
vi.mock('../engine', async () => ({ createEngine: (await import('../engine/mock')).createEngine }));

function Where() {
  return <output data-testid="path">{useLocation().pathname}</output>;
}

function renderApp(path = '/start') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nProvider lang="en">
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/start" element={<Start />} />
              <Route path="/exercise" element={<Exercise />} />
              <Route path="/diagnosis" element={<Diagnosis />} />
              <Route path="/reflect" element={<Reflect />} />
              <Route path="/result" element={<p>result</p>} />
            </Routes>
            <Where />
          </SessionProvider>
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(fixture))));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('screens part 1', () => {
  it('asks for the topic and the think language before searching', async () => {
    renderApp();
    const [think, cls] = await screen.findAllByRole('combobox');
    expect(cls).toHaveValue('German (Deutsch)');
    expect(think).toHaveValue('');
    fireEvent.click(screen.getByRole('button', { name: 'Find my topic' }));
    expect(screen.getAllByRole('alert')).toHaveLength(2);
    expect(
      screen.getByRole('textbox', { name: 'What are you stuck on in maths?' }),
    ).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
  });

  it('asks the two language questions first; the class language only offers prepared ones', async () => {
    renderApp();
    const [think, cls] = await screen.findAllByRole('combobox');
    const box = screen.getByRole('textbox', { name: 'What are you stuck on in maths?' });
    if (!think || !cls) throw new Error('no combobox');
    // Document order: think language, class language, then the problem box.
    expect(think.compareDocumentPosition(cls) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(cls.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.change(cls, { target: { value: '' } });
    fireEvent.focus(cls);
    fireEvent.keyDown(cls, { key: 'ArrowDown' });
    const codes = screen.getAllByRole('option').map((o) => o.textContent);
    expect(codes).toHaveLength(4);
    fireEvent.change(cls, { target: { value: 'arab' } });
    expect(screen.queryAllByRole('option')).toHaveLength(0);
    // The think language stays open to any language.
    fireEvent.change(think, { target: { value: 'arab' } });
    expect(screen.getAllByRole('option').length).toBeGreaterThan(0);
  });

  it('always lists every covered topic as a button', async () => {
    renderApp();
    const list = await screen.findByTestId('covered-topics');
    const names = within(list)
      .getAllByRole('button')
      .map((b) => b.textContent);
    expect(names).toEqual([
      'Conditional probability',
      'Solving linear equations',
      'Area of rectangles (word problems)',
    ]);
  });

  it('suggests the closest topic and waits for the learner to confirm it', async () => {
    renderApp();
    const [think] = await screen.findAllByRole('combobox');
    if (!think) throw new Error('no combobox');
    fireEvent.change(think, { target: { value: 'engl' } });
    fireEvent.keyDown(think, { key: 'Enter' });
    fireEvent.change(screen.getByRole('textbox', { name: 'What are you stuck on in maths?' }), {
      target: { value: 'P(A|B)' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Find my topic' }));
    const suggestion = await screen.findByTestId('topic-suggestion');
    expect(suggestion).toHaveTextContent('Closest topic we cover: Conditional probability');
    expect(suggestion).toHaveTextContent('Is this what you need?');
    // Never starts by itself.
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
    expect(within(screen.getByTestId('covered-topics')).getAllByRole('button')).toHaveLength(3);
    fireEvent.click(within(suggestion).getByRole('button', { name: 'Yes, start with this topic' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}')).toMatchObject({
      entryId: 'entry_cond_prob',
      problemText: 'P(A|B)',
    });
  });

  it('says honestly when a topic is not covered, and still lists the covered ones', async () => {
    renderApp();
    const [think] = await screen.findAllByRole('combobox');
    if (!think) throw new Error('no combobox');
    fireEvent.change(think, { target: { value: 'engl' } });
    fireEvent.keyDown(think, { key: 'Enter' });
    fireEvent.change(screen.getByRole('textbox', { name: 'What are you stuck on in maths?' }), {
      target: { value: 'derivatives with the quotient rule' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Find my topic' }));
    expect(await screen.findByTestId('topic-not-covered')).toHaveTextContent(
      "We don't cover this topic yet",
    );
    expect(screen.queryByTestId('topic-suggestion')).toBeNull();
    expect(within(screen.getByTestId('covered-topics')).getAllByRole('button')).toHaveLength(3);
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
  });

  it('runs the area flow from the start screen to the result (language barrier)', async () => {
    renderApp();
    const [think] = await screen.findAllByRole('combobox');
    if (!think) throw new Error('no combobox');
    fireEvent.change(think, { target: { value: 'turk' } });
    fireEvent.keyDown(think, { key: 'Enter' });
    // The UI follows the think language: it is Turkish from here on.
    expect(document.documentElement.lang).toBe('tr');

    const list = screen.getByTestId('covered-topics');
    const area = list.querySelector('[data-topic="entry_area_rect"]');
    if (!area) throw new Error('no area topic');
    // Topic titles in Turkish are machine translations: labelled.
    expect(area).toHaveTextContent('otomatik çevrildi');
    fireEvent.click(area);

    // The entry exercise in the class language, with its source and the auto-translated label.
    expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    const entry = fixture.entries.find((e) => e.id === 'entry_area_rect');
    if (!entry) throw new Error('no entry');
    expect(document.body.textContent).toContain(entry.text.de.slice(0, 30));
    expect(screen.getByTestId('source-credit')).toHaveTextContent('GSM8K');
    expect(screen.getByTestId('source-credit')).toHaveTextContent('MIT');
    expect(screen.getByTestId('source-attribution')).toHaveTextContent(
      '© 2021 OpenAI, MIT License',
    );
    expect(screen.getByTestId('source-attribution')).toHaveAttribute('lang', 'en');
    // No failed attempt in v2 content: the panel is hidden.
    expect(screen.queryByText('Verilen cevap')).toBeNull();
    const next = document.querySelector('a[href="/diagnosis"]');
    if (!next) throw new Error('no link');
    fireEvent.click(next);

    // Diagnosis (mock engine): the first question, first in the class language.
    expect(screen.getByTestId('path')).toHaveTextContent('/diagnosis');
    expect(screen.getByRole('heading', { level: 2 })).toHaveAttribute('lang', 'de');
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '0' } });
    fireEvent.submit(screen.getByRole('textbox').closest('form') as HTMLFormElement);

    // Then the same question in the think language: answer it right.
    expect(screen.getByRole('heading', { level: 2 })).toHaveAttribute('lang', 'tr');
    const first = fixture.questions.find((q) => q.concept === 'ccss_3_md_c_7_b');
    if (!first) throw new Error('no question');
    fireEvent.change(screen.getByRole('textbox'), { target: { value: first.answer } });
    fireEvent.submit(screen.getByRole('textbox').closest('form') as HTMLFormElement);

    // Reflection.
    expect(await screen.findByRole('group')).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/reflect');
    // Concept names in Turkish are machine translations: labelled.
    expect(
      within(screen.getByRole('group')).getAllByText('(otomatik çevrildi)').length,
    ).toBeGreaterThan(0);
    const options = within(screen.getByRole('group')).getAllByRole('radio');
    const notSure = options[options.length - 1];
    if (!notSure) throw new Error('no option');
    fireEvent.click(notSure);
    fireEvent.click(screen.getByRole('button'));
    expect(screen.getByTestId('path')).toHaveTextContent('/result');
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}')).toMatchObject({
      reflection: 'not_sure',
      thinkLang: 'tr',
      classLang: 'de',
      diagnosis: { outcome: 'language' },
    });
  });

  it('clears a stored class language that has no prepared content; the learner picks again', async () => {
    window.sessionStorage.setItem(
      'edurism.session.v2',
      JSON.stringify({
        thinkLang: 'fr',
        classLang: 'fr',
        entryId: null,
        seed: 2026,
        answers: [],
        diagnosis: null,
        reflection: null,
        repairStep: 0,
      }),
    );
    renderApp();
    const [, cls] = await screen.findAllByRole('combobox');
    expect(cls).toHaveValue('');
    const area = screen
      .getByTestId('covered-topics')
      .querySelector('[data-topic="entry_area_rect"]');
    if (!area) throw new Error('no area topic');
    fireEvent.click(area);
    expect(screen.getByText('Please choose the language of your class.')).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
  });

  it('skips the reflection and claims nothing when no question could be asked', async () => {
    // Only reachable from a stored session (the class picker offers prepared languages only).
    window.sessionStorage.setItem(
      'edurism.session.v2',
      JSON.stringify({
        thinkLang: 'fr',
        classLang: 'fr',
        entryId: 'entry_area_rect',
        seed: 2026,
        answers: [],
        diagnosis: {
          outcome: 'unknown',
          root: null,
          languageBarrier: false,
          confidence: 0,
          pLanguageBarrier: 0,
          mastered: [],
          blockingTermIds: [],
          questionsAsked: 0,
        },
        reflection: null,
        repairStep: 0,
      }),
    );
    renderApp('/diagnosis');
    expect(await screen.findByText('result')).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/result');
  });
});
