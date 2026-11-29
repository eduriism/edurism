// The Sprout mark (branding/build.py). A seedling growing from the found node.
// `tone="dark"` is for navy grounds (cloud mark, lime node): the primary logo.
// `tone="light"` is for light grounds: navy mark, lime node with a navy centre. Drawn inline
// here instead of the outlined node of branding/logos/sprout-light.svg, which looks heavy at
// header size; the logo files themselves are unchanged.

import type { CSSProperties } from 'react';

export interface SproutProps {
  tone?: 'dark' | 'light';
  className?: string;
  /** Grow once: the stem draws itself, then the node lands (static under reduced motion). */
  grow?: boolean;
}

export function Sprout({ tone = 'dark', className, grow = false }: SproutProps) {
  const fg = tone === 'dark' ? '#F7FAFC' : '#102C40';
  const node = '#DBFF00';
  const knockout = '#102C40';
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" focusable="false" className={className}>
      <path
        d="M32 50 V22"
        stroke={fg}
        strokeWidth="4"
        strokeLinecap="round"
        {...(grow
          ? {
              className: 'trail-draw',
              strokeDasharray: 28,
              style: { '--trail-len': '28px' } as CSSProperties,
            }
          : {})}
      />
      <g className={grow ? 'trail-fade' : undefined}>
        <path d="M32 38 C20 38 11 31 11 19 C23 19 32 26 32 38 Z" fill={fg} />
        <path d="M32 29 C41 29 52 23 52 12 C41 12 32 18 32 29 Z" fill={fg} opacity=".6" />
      </g>
      <g
        className={grow ? 'trail-found' : undefined}
        style={grow ? { transformOrigin: '32px 53px', transformBox: 'view-box' } : undefined}
      >
        <circle cx="32" cy="53" r="8" fill={node} />
        <circle cx="32" cy="53" r="3.36" fill={knockout} />
      </g>
    </svg>
  );
}

/** Logo + wordmark (Lexend 600). `dark` on navy grounds, `light` on light ones. */
export function Wordmark({ tone = 'dark' }: { tone?: 'dark' | 'light' }) {
  return (
    <span className="inline-flex items-center gap-2">
      <Sprout tone={tone} className="size-8" />
      <span
        className={`text-[1.375rem] font-semibold tracking-[-0.03em] ${tone === 'dark' ? 'text-cloud' : 'text-navy'}`}
      >
        Edurism
      </span>
    </span>
  );
}
