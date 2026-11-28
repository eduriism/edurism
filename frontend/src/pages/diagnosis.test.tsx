// The diagnosis screen on the real content with the real engine.
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import real from '../../../content/content.json';
import { ContentProvider } from '../content/ContentProvider';
import { parseContent } from '../content/load';
import { createEngine } from '../engine/engine';
import { I18nProvider } from '../i18n/I18nProvider';
import { SessionProvider, type SessionState } from '../state/session';
import Diagnosis from './Diagnosis';

const content = parseContent(real).content;

function seed(entryId: string, answers: SessionState['answers']) {
  const state: SessionState = {
    thinkLang: 'en',
    classLang: 'de',
    entryId,
    seed: 2026,
    answers,
    diagnosis: null,
    reflection: null,
    repairStep: 0,
  };
  window.sessionStorage.setItem('edurism.session.v2', JSON.stringify(state));
}

function renderDiagnosis() {
  return render(
    <MemoryRouter initialEntries={['/diagnosis']}>
      <I18nProvider lang="en">
        <ContentProvider>
          <SessionProvider>
            <Routes>
              <Route path="/diagnosis" element={<Diagnosis />} />
            </Routes>
          </SessionProvider>
        </ContentProvider>
      </I18nProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  window.sessionStorage.clear();
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(JSON.stringify(real))));
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Diagnosis language chip', () => {
  it.each(content.entries.map((e) => e.id))(
    '%s: "Same question" only after the same question was asked in the class language',
    async (entryId) => {
      const engine = createEngine(content, {
        entryId,
        thinkLang: 'en',
        classLang: 'de',
        seed: 2026,
      });
      // Walk until the engine offers a think-language ask, answering wrong.
      const answers: SessionState['answers'] = [];
      let ask = engine.next();
      while (ask !== null && ask.lang !== 'think') {
        engine.answer(ask, false);
        answers.push({ ask, raw: 'x', correct: false });
        ask = engine.next();
      }
      if (ask === null) return;
      seed(entryId, answers);
      renderDiagnosis();
      await screen.findByRole('heading', { level: 2 });
      const before = answers.some(
        (a) => a.ask.questionId === ask.questionId && a.ask.lang === 'class',
      );
      if (before) {
        expect(screen.getByText('Same question, in English')).toBeInTheDocument();
      } else {
        expect(screen.queryByText(/Same question/)).toBeNull();
        expect(screen.getByText('In English')).toBeInTheDocument();
      }
    },
  );
});
