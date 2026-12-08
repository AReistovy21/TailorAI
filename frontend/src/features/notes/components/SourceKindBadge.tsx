import { useT } from '@/lib/i18n';
import type { SourceKind } from '../api';

interface SourceKindBadgeProps {
  sourceKind: SourceKind;
}

const BADGE_STYLES: Record<SourceKind, string> = {
  manual: 'border-borderRaised bg-elevated text-ink',
  upload: 'border-accent/40 bg-accent/10 text-accent',
  samsung: 'border-ok/40 bg-ok/10 text-ok',
  drive: 'border-warn/40 bg-warn/10 text-warn',
};

export function SourceKindBadge({ sourceKind }: SourceKindBadgeProps) {
  const t = useT();
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${BADGE_STYLES[sourceKind]}`}
    >
      {t.notes.sourceKinds[sourceKind]}
    </span>
  );
}
