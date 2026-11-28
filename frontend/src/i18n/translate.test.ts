import { describe, expect, it } from 'vitest';
import en from './locales/en.json';
import de from './locales/de.json';
import tr from './locales/tr.json';
import es from './locales/es.json';
import { resolveUiLang, translate } from './translate';

describe('locales', () => {
  it.each([
    ['de', de],
    ['tr', tr],
    ['es', es],
  ])('%s has exactly the English keys', (_lang, catalog) => {
    expect(Object.keys(catalog).sort()).toEqual(Object.keys(en).sort());
  });
});

describe('resolveUiLang', () => {
  it('maps prepared languages and regions, and falls back to English', () => {
    expect(resolveUiLang('de')).toBe('de');
    expect(resolveUiLang('de-AT')).toBe('de');
    expect(resolveUiLang('TR')).toBe('tr');
    expect(resolveUiLang('uk')).toBe('en');
    expect(resolveUiLang('ar')).toBe('en');
  });
});

describe('translate', () => {
  it('returns the message in the UI language', () => {
    expect(translate('de', 'start.submit')).toBe('Meinen nächsten Schritt finden');
  });

  it('fills placeholders and leaves unknown ones', () => {
    expect(translate('en', 'diagnosis.sameInYours', { language: 'Turkish', x: 1 })).toBe(
      'Same question, in Turkish',
    );
    expect(translate('en', 'diagnosis.sameInYours')).toBe('Same question, in {language}');
  });
});
