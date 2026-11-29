import { render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
// The real v2 content pack.
import fixtureJson from '../../../content/content.json';
import { ContentProvider } from '../content/ContentProvider';
import { GRAPH_URL } from '../content/graph';
import { CONTENT_URL } from '../content/load';
import { I18nProvider } from '../i18n/I18nProvider';
import Teacher from '../pages/Teacher';

// No graph.json here: the app falls back to the static v2 pack.
const fetchMock = vi.fn((url: string) => {
  if (url === GRAPH_URL) return Promise.resolve(new Response('', { status: 404 }));
  expect(url).toBe(CONTENT_URL);
  return Promise.resolve(new Response(JSON.stringify(fixtureJson)));
});

beforeEach(() => {
  fetchMock.mockClear();
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

function renderTeacher(lang = 'en') {
  return render(
    <I18nProvider lang={lang}>
      <ContentProvider>
        <Teacher />
      </ContentProvider>
    </I18nProvider>,
  );
}

describe('Teacher page', () => {
  it('shows the sample-data label, the summary and a table for the heatmap', async () => {
    renderTeacher();
    expect(await screen.findByRole('heading', { level: 1, name: 'Class overview' })).toBeVisible();
    expect(screen.getByText('Sample data')).toBeVisible();
    expect(screen.getByTestId('sample-note')).toHaveTextContent('24 learners');
    expect(screen.getByTestId('reteach-first')).toHaveTextContent('What to reteach first');
    expect(screen.getByTestId('language-support')).toHaveTextContent('%');

    const table = screen.getByRole('table', { name: 'Learners per starting concept' });
    const rows = within(table).getAllByRole('row');
    // Header row + one row per map concept; learner counts add up to the diagnosed roots.
    const counts = rows.slice(1).map((r) => Number(within(r).getAllByRole('cell')[0]?.textContent));
    const svgNodes = screen.getByTestId('class-heatmap-svg').querySelectorAll('[data-concept]');
    expect(counts).toHaveLength(svgNodes.length);
    expect(counts.reduce((a, b) => a + b, 0)).toBeLessThanOrEqual(24);
  });

  it('says when concept names are machine translations (German UI)', async () => {
    renderTeacher('de');
    expect(await screen.findByTestId('names-auto')).toHaveTextContent('automatisch übersetzt');
  });

  it('only fetches the content files (no other network calls)', async () => {
    renderTeacher();
    await screen.findByRole('table');
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([GRAPH_URL, CONTENT_URL]);
  });

  it('is translated', async () => {
    renderTeacher('de');
    expect(await screen.findByText('Beispieldaten')).toBeVisible();
    expect(screen.getByRole('table', { name: 'Lernende pro Startkonzept' })).toBeVisible();
  });
});
