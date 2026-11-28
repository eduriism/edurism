import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react';

/**
 * ISO 639-1 codes plus a few widely spoken languages that only have a longer code.
 * Names come from `Intl.DisplayNames`, so no language names are hard-coded.
 */
export const LANGUAGE_CODES: readonly string[] = [
  'af',
  'ak',
  'am',
  'ar',
  'as',
  'az',
  'be',
  'bg',
  'bm',
  'bn',
  'bo',
  'br',
  'bs',
  'ca',
  'ce',
  'co',
  'cs',
  'cy',
  'da',
  'de',
  'dz',
  'ee',
  'el',
  'en',
  'eo',
  'es',
  'et',
  'eu',
  'fa',
  'ff',
  'fi',
  'fo',
  'fr',
  'fy',
  'ga',
  'gd',
  'gl',
  'gn',
  'gu',
  'ha',
  'he',
  'hi',
  'hr',
  'ht',
  'hu',
  'hy',
  'id',
  'ig',
  'is',
  'it',
  'ja',
  'jv',
  'ka',
  'kk',
  'km',
  'kn',
  'ko',
  'ks',
  'ku',
  'ky',
  'la',
  'lb',
  'lg',
  'ln',
  'lo',
  'lt',
  'lv',
  'mg',
  'mi',
  'mk',
  'ml',
  'mn',
  'mr',
  'ms',
  'mt',
  'my',
  'ne',
  'nl',
  'no',
  'ny',
  'om',
  'or',
  'pa',
  'pl',
  'ps',
  'pt',
  'qu',
  'rm',
  'rn',
  'ro',
  'ru',
  'rw',
  'sa',
  'sd',
  'si',
  'sk',
  'sl',
  'sm',
  'sn',
  'so',
  'sq',
  'sr',
  'st',
  'su',
  'sv',
  'sw',
  'ta',
  'te',
  'tg',
  'th',
  'ti',
  'tk',
  'tl',
  'tn',
  'to',
  'tr',
  'ts',
  'tt',
  'ug',
  'uk',
  'ur',
  'uz',
  've',
  'vi',
  'wo',
  'xh',
  'yi',
  'yo',
  'zh',
  'zu',
  'ckb',
  'fil',
  'yue',
  'prs',
  'kmr',
  'hmn',
  'haw',
  'ceb',
  'tig',
  'syr',
  'aii',
];

export interface LanguageOption {
  code: string;
  /** Name in the UI language. */
  name: string;
  /** Name in the language itself (may equal `name`). */
  nativeName: string;
}

function capitalize(s: string, locale: string): string {
  if (!s) return s;
  try {
    return s.charAt(0).toLocaleUpperCase(locale) + s.slice(1);
  } catch {
    return s.charAt(0).toUpperCase() + s.slice(1);
  }
}

function displayName(code: string, inLocale: string): string | undefined {
  try {
    const dn = new Intl.DisplayNames([inLocale], { type: 'language', fallback: 'none' });
    const n = dn.of(code);
    return n ? capitalize(n, inLocale) : undefined;
  } catch {
    return undefined;
  }
}

/** Build the language list, named in `uiLang` and in each language's own name. */
export function buildLanguageOptions(
  uiLang: string,
  codes: readonly string[] = LANGUAGE_CODES,
): LanguageOption[] {
  const seen = new Set<string>();
  const out: LanguageOption[] = [];
  for (const code of codes) {
    if (seen.has(code)) continue;
    seen.add(code);
    const name = displayName(code, uiLang);
    if (!name || name.toLowerCase() === code) continue;
    const nativeName = displayName(code, code) ?? name;
    out.push({ code, name, nativeName });
  }
  let collator: Intl.Collator;
  try {
    collator = new Intl.Collator(uiLang);
  } catch {
    collator = new Intl.Collator();
  }
  return out.sort((a, b) => collator.compare(a.name, b.name));
}

function normalize(s: string): string {
  return s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
}

/** Filter options by name (UI language or own name) or code. Prefix matches come first. */
export function filterLanguages(
  options: LanguageOption[],
  query: string,
  pinned: readonly string[] = [],
): LanguageOption[] {
  const q = normalize(query);
  if (!q) {
    const pinnedOpts = pinned
      .map((c) => options.find((o) => o.code === c))
      .filter((o): o is LanguageOption => Boolean(o));
    return [...pinnedOpts, ...options.filter((o) => !pinned.includes(o.code))];
  }
  const prefix: LanguageOption[] = [];
  const inner: LanguageOption[] = [];
  for (const o of options) {
    const fields = [normalize(o.name), normalize(o.nativeName), o.code.toLowerCase()];
    if (
      fields.some((f) => f.startsWith(q)) ||
      fields.some((f) => f.split(/[\s()-]+/).some((w) => w.startsWith(q)))
    ) {
      prefix.push(o);
    } else if (fields.some((f) => f.includes(q))) {
      inner.push(o);
    }
  }
  return [...prefix, ...inner];
}

export interface LanguagePickerProps {
  /** Visible label, e.g. "Which language do you think in?" */
  label: string;
  /** Selected BCP-47 code, or null. */
  value: string | null;
  onChange: (code: string) => void;
  /** Language the UI is shown in; names are given in this language too. */
  uiLang: string;
  /** Translated text shown when nothing matches the search. */
  noResultsText: string;
  /** Optional translated hint shown under the label. */
  hint?: string;
  placeholder?: string;
  /** Codes listed first while the search is empty. */
  pinned?: readonly string[];
}

/** Searchable language picker following the WAI-ARIA combobox (list autocomplete) pattern. */
export function LanguagePicker({
  label,
  value,
  onChange,
  uiLang,
  noResultsText,
  hint,
  placeholder,
  pinned = [],
}: LanguagePickerProps) {
  const baseId = useId();
  const inputId = `${baseId}-input`;
  const listId = `${baseId}-list`;
  const hintId = `${baseId}-hint`;
  const options = useMemo(() => buildLanguageOptions(uiLang), [uiLang]);
  const selected = options.find((o) => o.code === value) ?? null;
  const selectedLabel = selected ? labelFor(selected) : '';

  // While typing, the input shows the query; otherwise it shows the selected language.
  const [query, setQuery] = useState('');
  const [editing, setEditing] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const listRef = useRef<HTMLDivElement>(null);

  const filtered = useMemo(
    () => filterLanguages(options, editing ? query : '', pinned),
    [options, query, editing, pinned],
  );

  useEffect(() => {
    if (!open || active < 0) return;
    const el = listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`);
    // scrollIntoView is missing in some test DOMs.
    if (el && typeof el.scrollIntoView === 'function') el.scrollIntoView({ block: 'nearest' });
  }, [active, open]);

  const optionId = (i: number) => `${baseId}-opt-${i}`;

  function openList(startIndex?: number) {
    setOpen(true);
    if (startIndex !== undefined) setActive(startIndex);
    else {
      const idx = filtered.findIndex((o) => o.code === value);
      setActive(idx >= 0 ? idx : 0);
    }
  }

  function choose(opt: LanguageOption) {
    onChange(opt.code);
    setEditing(false);
    setQuery('');
    setOpen(false);
    setActive(-1);
  }

  function closeAndRestore() {
    setOpen(false);
    setActive(-1);
    setEditing(false);
    setQuery('');
  }

  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    const n = filtered.length;
    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        if (!open) openList();
        else if (n > 0) setActive((a) => (a + 1) % n);
        break;
      case 'ArrowUp':
        e.preventDefault();
        if (!open) openList(n > 0 ? n - 1 : -1);
        else if (n > 0) setActive((a) => (a <= 0 ? n - 1 : a - 1));
        break;
      case 'Home':
        if (open && n > 0) {
          e.preventDefault();
          setActive(0);
        }
        break;
      case 'End':
        if (open && n > 0) {
          e.preventDefault();
          setActive(n - 1);
        }
        break;
      case 'Enter': {
        if (open && active >= 0 && active < n) {
          e.preventDefault();
          const opt = filtered[active];
          if (opt) choose(opt);
        }
        break;
      }
      case 'Escape':
        if (open) {
          e.preventDefault();
          closeAndRestore();
        } else if (editing) {
          e.preventDefault();
          closeAndRestore();
        }
        break;
      case 'Tab':
        if (open) closeAndRestore();
        break;
      default:
        break;
    }
  }

  const activeId = open && active >= 0 && active < filtered.length ? optionId(active) : undefined;

  return (
    <div className="relative w-full">
      <label htmlFor={inputId} className="block text-lg font-semibold text-ink">
        {label}
      </label>
      {hint ? (
        <p id={hintId} className="mt-1 text-sm text-ink-muted">
          {hint}
        </p>
      ) : null}
      <input
        id={inputId}
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={activeId}
        aria-describedby={hint ? hintId : undefined}
        autoComplete="off"
        spellCheck={false}
        placeholder={placeholder}
        value={editing ? query : selectedLabel}
        onChange={(e) => {
          setEditing(true);
          setQuery(e.target.value);
          setOpen(true);
          setActive(e.target.value.trim() ? 0 : -1);
        }}
        onFocus={(e) => {
          e.currentTarget.select();
        }}
        onClick={() => {
          if (!open) openList();
        }}
        onBlur={closeAndRestore}
        onKeyDown={onKeyDown}
        className="mt-2 block min-h-11 w-full rounded-lg border-2 border-ink-muted bg-surface-raised px-3 py-2 text-base text-ink focus:border-primary"
      />
      <div
        ref={listRef}
        id={listId}
        role="listbox"
        aria-label={label}
        hidden={!open}
        className="absolute z-20 mt-1 max-h-72 w-full overflow-auto rounded-lg border-2 border-line bg-surface-raised py-1 shadow-lg"
      >
        {filtered.map((opt, i) => (
          // The keyboard stays in the input (aria-activedescendant), so options only take
          // programmatic focus (tabIndex -1) and keys are handled on the input.
          // eslint-disable-next-line jsx-a11y/click-events-have-key-events
          <div
            key={opt.code}
            id={optionId(i)}
            data-index={i}
            role="option"
            tabIndex={-1}
            aria-selected={opt.code === value}
            onMouseDown={(e) => {
              e.preventDefault();
            }}
            onClick={() => {
              choose(opt);
            }}
            onMouseMove={() => {
              setActive(i);
            }}
            className={`flex min-h-11 cursor-pointer items-center justify-between gap-3 px-3 py-2 text-base text-ink ${
              i === active
                ? 'bg-primary/15 outline outline-2 -outline-offset-2 outline-primary'
                : ''
            }`}
          >
            <span className="flex flex-wrap items-baseline gap-x-2">
              <span>{opt.name}</span>
              {opt.nativeName !== opt.name ? (
                <span lang={opt.code} dir="auto" className="text-ink-muted">
                  {opt.nativeName}
                </span>
              ) : null}
            </span>
            {opt.code === value ? (
              <span aria-hidden="true" className="text-primary">
                ✓
              </span>
            ) : null}
          </div>
        ))}
      </div>
      <p
        role="status"
        className={open && filtered.length === 0 ? 'mt-1 px-3 py-2 text-ink-muted' : 'sr-only'}
      >
        {open && filtered.length === 0 ? noResultsText : ''}
      </p>
    </div>
  );
}

function labelFor(o: LanguageOption): string {
  return o.nativeName !== o.name ? `${o.name} (${o.nativeName})` : o.name;
}

export default LanguagePicker;
