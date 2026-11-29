/**
 * Loading state: three trail nodes that pulse in turn, plus the visible text.
 * `navy` sits on the navy band, `light` on a light page or card. Static under reduced motion.
 */
export function TrailLoader({
  text,
  tone = 'light',
  className = '',
}: {
  text: string;
  tone?: 'navy' | 'light';
  className?: string;
}) {
  const node = tone === 'navy' ? 'bg-lime' : 'bg-navy';
  const line = tone === 'navy' ? 'bg-harbor' : 'bg-mist';
  const ink = tone === 'navy' ? 'text-navy-tint' : 'text-slate';
  return (
    <div role="status" className={`flex items-center gap-3 ${className}`}>
      <span aria-hidden="true" className="flex shrink-0 items-center">
        {[0, 150, 300].map((delay, i) => (
          <span key={delay} className="flex items-center">
            {i > 0 ? <span className={`h-0.5 w-3 ${line}`} /> : null}
            <span
              className={`loader-node size-2.5 rounded-full ${node}`}
              style={{ animationDelay: `${delay}ms` }}
            />
          </span>
        ))}
      </span>
      <span className={`text-base ${ink}`}>{text}</span>
    </div>
  );
}

export default TrailLoader;
