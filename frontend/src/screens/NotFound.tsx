import { useId } from 'react';
import { Link } from 'react-router';
import { Sprout } from '../components/brand/Sprout';
import { FlowPage } from '../components/FlowPage';
import { useT } from '../i18n/useT';

export function NotFound() {
  const t = useT();
  const ids = useId();
  return (
    <FlowPage
      titleId={`${ids}-title`}
      title={t('notFound.title')}
      band={
        <>
          <Sprout className="size-12" />
          <Link to="/" className="btn-lime min-h-14 self-start px-8 text-lg">
            {t('notFound.back')}
          </Link>
        </>
      }
    />
  );
}
