// Scripts written right-to-left (L5). Math inside RTL text stays LTR (handled by MathText).
const RTL_LANGS = new Set(['ar', 'fa', 'ur', 'he', 'iw', 'yi', 'ps', 'sd', 'ug', 'dv', 'ckb']);
const RTL_SCRIPTS = new Set(['Arab', 'Hebr', 'Thaa', 'Syrc', 'Nkoo', 'Adlm', 'Rohg']);

/** Text direction for a BCP-47 tag, e.g. "ar" → "rtl", "az-Arab" → "rtl", "de" → "ltr". */
export function textDirection(lang: string): 'ltr' | 'rtl' {
  try {
    const locale = new Intl.Locale(lang);
    if (locale.script !== undefined) return RTL_SCRIPTS.has(locale.script) ? 'rtl' : 'ltr';
    return RTL_LANGS.has(locale.language) ? 'rtl' : 'ltr';
  } catch {
    return 'ltr';
  }
}
