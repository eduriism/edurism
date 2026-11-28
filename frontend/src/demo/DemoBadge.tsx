import { useEffect, useState } from 'react';
import { useI18n } from '../i18n/useT';
import { useSession } from '../state/session';
import { isDemoMode } from './demo';

/**
 * Small "Demo mode" label for the app header. In demo mode it also shows the UI in the
 * think language on load, so the pitch looks the same on any laptop.
 */
export function DemoBadge() {
  const { t, setLang } = useI18n();
  const { state } = useSession();
  const [demo] = useState(() => isDemoMode());
  const [thinkOnLoad] = useState(state.thinkLang);

  useEffect(() => {
    if (demo && thinkOnLoad !== null) setLang(thinkOnLoad);
  }, [demo, thinkOnLoad, setLang]);

  if (!demo) return null;
  return (
    <span className="ms-auto shrink-0 rounded-full border border-warn px-3 py-1 text-sm font-semibold text-warn">
      {t('demo.badge')}
    </span>
  );
}
