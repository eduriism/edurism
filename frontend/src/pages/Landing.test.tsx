import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import { I18nProvider } from '../i18n/I18nProvider';
import { Landing } from './Landing';

describe('Landing', () => {
  it('is in English even when the interface language is German', () => {
    const { container } = render(
      <I18nProvider lang="de">
        <MemoryRouter>
          <Landing />
        </MemoryRouter>
      </I18nProvider>,
    );
    expect(screen.getByText('Wrong answer.')).toBeInTheDocument();
    expect(screen.queryByText('Falsche Antwort.')).not.toBeInTheDocument();
    expect(screen.getAllByText('Your next step').length).toBeGreaterThan(0);
    expect(container.querySelector('[lang="en"][dir="ltr"]')).not.toBeNull();
  });
});
