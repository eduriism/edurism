import katex from 'katex';
import 'katex/dist/katex.min.css';
import { Fragment, useContext, useMemo } from 'react';
import { I18nContext } from '../i18n/I18nProvider';
import { translate } from '../i18n/translate';

export type MathSegment = { kind: 'text'; value: string } | { kind: 'math'; value: string };

/**
 * Split a content string into plain text and inline LaTeX (`$…$`).
 * An unmatched `$` stays plain text. `\$` is a literal dollar sign.
 */
export function splitMath(text: string): MathSegment[] {
  const segments: MathSegment[] = [];
  let buffer = '';
  let i = 0;
  while (i < text.length) {
    const ch = text.charAt(i);
    if (ch === '\\' && text[i + 1] === '$') {
      buffer += '$';
      i += 2;
      continue;
    }
    if (ch === '$') {
      const end = findClosing(text, i + 1);
      if (end > i + 1) {
        if (buffer) segments.push({ kind: 'text', value: buffer });
        buffer = '';
        segments.push({ kind: 'math', value: text.slice(i + 1, end) });
        i = end + 1;
        continue;
      }
    }
    buffer += ch;
    i += 1;
  }
  if (buffer) segments.push({ kind: 'text', value: buffer });
  return segments;
}

function findClosing(text: string, from: number): number {
  for (let j = from; j < text.length; j++) {
    if (text[j] === '\\') {
      j += 1;
      continue;
    }
    if (text[j] === '$') return j;
  }
  return -1;
}

/** Math that needs its own line, e.g. a two-way table written as `\begin{array}…\end{array}`. */
export function isBlockMath(latex: string): boolean {
  return /\\begin\{(array|matrix|tabular|aligned)\}/.test(latex);
}

/**
 * Renders text with inline KaTeX math. Math is always left-to-right. Tables (arrays) get a line
 * of their own and scroll sideways on narrow screens instead of overflowing, also in RTL layouts.
 */
export function MathText({ text }: { text: string }) {
  const segments = useMemo(() => splitMath(text), [text]);
  // Works outside the I18nProvider too (English).
  const i18n = useContext(I18nContext);
  const tableLabel = i18n ? i18n.t('block.mathTable') : translate('en', 'block.mathTable');
  return (
    <>
      {segments.map((seg, idx) =>
        seg.kind === 'text' ? (
          <Fragment key={idx}>{seg.value}</Fragment>
        ) : (
          <span
            key={idx}
            dir="ltr"
            data-math={isBlockMath(seg.value) ? 'block' : 'inline'}
            // A wide table scrolls sideways: keyboard users can focus and scroll it.
            {...(isBlockMath(seg.value)
              ? { tabIndex: 0, role: 'region', 'aria-label': tableLabel }
              : {})}
            className={
              isBlockMath(seg.value)
                ? 'math block max-w-full overflow-x-auto py-2 text-left'
                : 'math inline-block'
            }
            // KaTeX output is generated from our own validated content.
            dangerouslySetInnerHTML={{
              __html: katex.renderToString(seg.value, {
                throwOnError: false,
                output: 'htmlAndMathml',
              }),
            }}
          />
        ),
      )}
    </>
  );
}

export default MathText;
