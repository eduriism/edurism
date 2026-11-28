import { fireEvent, render, screen } from '@testing-library/react';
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
  it('moves focus into the new page on every route change', async () => {
    renderAt('/');
    const start = await screen.findByRole('link', { name: 'Start' });
    start.focus();
    fireEvent.click(start);
    await screen.findByRole('heading', { level: 1, name: "Let's find your next step" });
    const main = document.getElementById('main');
    expect(main?.contains(document.activeElement)).toBe(true);
    // Again from a link outside <main> (the logo in the header).
    const logo = screen.getByRole('link', { name: 'Edurism' });
    logo.focus();
    fireEvent.click(logo);
    await screen.findByRole('heading', { level: 1, name: /Find where learning broke/ });
    expect(document.activeElement).toBe(main);
  });

  it('renders the landing page at / with one way in', async () => {
    renderAt('/');
    expect(
      await screen.findByRole('heading', { level: 1, name: /Find where learning broke/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Start' })).toHaveAttribute('href', '/start');
  });

  it('renders the start screen at /start with translated text', async () => {
    renderAt('/start', 'de');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Finden wir deinen nächsten Schritt' }),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('de');
  });

  it('falls back to English UI for unprepared languages', async () => {
    renderAt('/start', 'uk');
    expect(
      await screen.findByRole('heading', { level: 1, name: "Let's find your next step" }),
    ).toBeInTheDocument();
  });

  it('shows a not-found page for unknown routes', async () => {
    renderAt('/nope');
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
  });
});
