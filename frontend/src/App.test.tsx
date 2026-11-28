import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { ContentProvider } from './content/ContentProvider';
import fixture from './content/fixture/content.json';
import { I18nProvider } from './i18n/I18nProvider';

beforeEach(() => {
  window.sessionStorage.clear();
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(fixture))));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

function renderAt(path: string, lang = 'en') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nProvider lang={lang}>
        <ContentProvider>
          <App />
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

describe('App shell', () => {
  it('renders onboarding at / with translated text', async () => {
    renderAt('/', 'de');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Finden wir deinen nächsten Schritt' }),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('de');
  });

  it('falls back to English UI for unprepared languages', async () => {
    renderAt('/', 'uk');
    expect(
      await screen.findByRole('heading', { level: 1, name: "Let's find your next step" }),
    ).toBeInTheDocument();
  });

  it('shows a not-found page for unknown routes', async () => {
    renderAt('/nope');
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
  });
});
