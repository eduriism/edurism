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

function renderApp() {
  return render(
    <MemoryRouter initialEntries={['/start']}>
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

  it('skips the reflection and claims nothing when no question can be asked', async () => {
    renderApp();
    const [think, cls] = await screen.findAllByRole('combobox');
    if (!think || !cls) throw new Error('no combobox');
    // French has no prepared text, and translation is off (no API): nothing can be asked.
    for (const box of [think, cls]) {
      fireEvent.change(box, { target: { value: 'french' } });
      fireEvent.keyDown(box, { key: 'Enter' });
    }
    const area = screen
      .getByTestId('covered-topics')
      .querySelector('[data-topic="entry_area_rect"]');
    if (!area) throw new Error('no area topic');
    fireEvent.click(area);
    const next = document.querySelector('a[href="/diagnosis"]');
    if (!next) throw new Error('no link');
    fireEvent.click(next);
    expect(await screen.findByText('result')).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/result');
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}')).toMatchObject({
      thinkLang: 'fr',
      classLang: 'fr',
      diagnosis: { outcome: 'unknown', questionsAsked: 0 },
    });
  });
});
