import type { JobStatus } from '@/features/jobs/api';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';

export interface StatusPillProps {
  status: JobStatus;
  className?: string;
}

const STATUS_STYLES: Record<JobStatus, string> = {
  queued: 'border-white/20 bg-white/5 text-ink/80',
  running: 'border-emerald-400/40 bg-emerald-400/10 text-emerald-300',
  succeeded: 'border-emerald-400/40 bg-emerald-400/10 text-emerald-300',
  failed: 'border-rose-400/45 bg-rose-500/15 text-rose-300',
  cancelled: 'border-amber-400/45 bg-amber-500/15 text-amber-300',
};

export function StatusPill({ status, className }: StatusPillProps) {
  const t = useT();
  const labels: Record<JobStatus, string> = {
    queued: t.jobs.queuedBadge,
    running: t.jobs.runningBadge,
    succeeded: t.jobs.succeededBadge,
    failed: t.jobs.failedBadge,
    cancelled: t.jobs.cancelledBadge,
  };

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-0.5 text-xs font-medium',
        STATUS_STYLES[status],
        className,
      )}
    >
      {labels[status]}
    </span>
  );
}
