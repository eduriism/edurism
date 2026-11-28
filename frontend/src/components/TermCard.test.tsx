import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { I18nProvider } from '../i18n/I18nProvider';
import { TermCard } from './TermCard';

describe('TermCard', () => {
  it('shows the term, its translation and a hint', () => {
    render(
      <I18nProvider lang="en">
        <TermCard
          term={{ text: 'Quadratmeter', lang: 'de' }}
          translation={{ text: 'metrekare', lang: 'tr' }}
          translationLanguageName="Turkish"
        />
      </I18nProvider>,
    );
    expect(screen.getByRole('heading', { name: 'Quadratmeter' })).toHaveAttribute('lang', 'de');
    expect(screen.getByText('metrekare')).toHaveAttribute('lang', 'tr');
    expect(screen.getByText('In Turkish')).toBeInTheDocument();
    expect(
      screen.getByText('When you read “Quadratmeter”, think “metrekare”.'),
    ).toBeInTheDocument();
  });

  it('sets rtl on right-to-left translations', () => {
    render(
      <I18nProvider lang="en">
        <TermCard
          term={{ text: 'Breite', lang: 'de' }}
          translation={{ text: 'عرض', lang: 'ar' }}
          translationLanguageName="Arabic"
        />
      </I18nProvider>,
    );
    expect(screen.getByText('عرض')).toHaveAttribute('dir', 'rtl');
  });

  it('gives a hint even without a translation', () => {
    render(
      <I18nProvider lang="en">
        <TermCard
          term={{ text: 'Breite', lang: 'de' }}
          translation={null}
          translationLanguageName=""
        />
      </I18nProvider>,
    );
    expect(screen.getByText(/Look for this word/)).toBeInTheDocument();
  });
});
