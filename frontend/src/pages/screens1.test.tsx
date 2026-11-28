import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fixture from '../content/fixture/content.json';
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
  it('asks for the problem and the think language before continuing', async () => {
    renderApp();
    const [think, cls] = await screen.findAllByRole('combobox');
    expect(cls).toHaveValue('German (Deutsch)');
    expect(think).toHaveValue('');
    fireEvent.click(screen.getByRole('button', { name: 'Find my next step' }));
    expect(screen.getAllByRole('alert')).toHaveLength(2);
    expect(screen.getByRole('textbox', { name: 'What are you stuck on?' })).toHaveAttribute(
      'aria-invalid',
      'true',
    );
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
  });

  it('falls back to the examples while the intake backend is not there', async () => {
    renderApp();
    const [think] = await screen.findAllByRole('combobox');
    if (!think) throw new Error('no combobox');
    fireEvent.change(think, { target: { value: 'engl' } });
    fireEvent.keyDown(think, { key: 'Enter' });
    fireEvent.change(screen.getByRole('textbox', { name: 'What are you stuck on?' }), {
      target: { value: 'Differentiate x/(x+1). I got 2/13.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Find my next step' }));
    expect(await screen.findByText(/can't read typed exercises yet/)).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent(/^\/start$/);
    // The learner's words are kept for the next screen.
    expect(JSON.parse(window.sessionStorage.getItem('edurism.session.v2') ?? '{}')).toMatchObject({
      problemText: 'Differentiate x/(x+1). I got 2/13.',
    });
  });

  it('runs the rectangle flow from onboarding to the result', async () => {
    renderApp();
    const [think] = await screen.findAllByRole('combobox');
    if (!think) throw new Error('no combobox');
    fireEvent.change(think, { target: { value: 'turk' } });
    fireEvent.keyDown(think, { key: 'Enter' });
    // The UI follows the think language: it is Turkish from here on.
    expect(document.documentElement.lang).toBe('tr');

    // Start from the rectangle example (its text now shows in Turkish).
    const rectangle = screen.getByText(/Bir çiçek tarhı/).closest('button');
    if (!rectangle) throw new Error('no rectangle example');
    fireEvent.click(rectangle);

    // Entry exercise with the failed attempt.
    expect(screen.getByTestId('path')).toHaveTextContent('/exercise');
    expect(screen.getByText(/Ein Beet ist 6 m lang/)).toBeInTheDocument();
    expect(document.body.textContent).toContain('22');
    fireEvent.click(screen.getByRole('button', { name: /Türkçe/ }));
    expect(screen.getByText(/Bir çiçek tarhı/)).toBeInTheDocument();
    const next = screen.getAllByRole('link')[0];
    if (!next) throw new Error('no link');
    fireEvent.click(next);

    // Diagnosis: one question per screen, first in the class language.
    expect(screen.getByTestId('path')).toHaveTextContent('/diagnosis');
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '1');
    expect(screen.getByRole('heading', { level: 2 })).toHaveAttribute('lang', 'de');
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '22' } });
    fireEvent.submit(screen.getByRole('textbox').closest('form') as HTMLFormElement);

    // Then in the think language.
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '2');
    expect(screen.getByRole('heading', { level: 2 })).toHaveAttribute('lang', 'tr');
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '24' } });
    fireEvent.submit(screen.getByRole('textbox').closest('form') as HTMLFormElement);

    // Reflection.
    expect(await screen.findByRole('group')).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/reflect');
    const group = screen.getByRole('group');
    const options = within(group).getAllByRole('radio');
    expect(options.length).toBeGreaterThanOrEqual(2);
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
});
