// Built on LearnHarness components/ui/status-badge.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { StatusBadge } from '@/components/ui/status-badge';
import { useT } from '@/lib/i18n';
import type { SourceKind } from '../api';
import { OriginIcon } from './OriginIcon';

const BADGE_COLORS: Partial<Record<SourceKind, string>> = {
  samsung: 'var(--lh-success)',
  drive: 'var(--lh-warning)',
};

export function SourceKindBadge({ sourceKind }: { sourceKind: SourceKind }) {
  const t = useT();
  const origin = sourceKind === 'drive' ? 'drive' : 'local';
  return (
    <span className="inline-flex items-center gap-1.5">
      <OriginIcon origin={origin} />
      <StatusBadge text={t.notes.sourceKinds[sourceKind]} color={BADGE_COLORS[sourceKind]} />
    </span>
  );
}
