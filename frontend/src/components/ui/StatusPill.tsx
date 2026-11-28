import type { JobStatus } from '@/features/jobs/api';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';

export type StatusPillTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

export type StatusPillProps =
  | {
      status: JobStatus;
      tone?: never;
      label?: never;
      className?: string;
    }
  | {
      status?: never;
      tone: StatusPillTone;
      label: string;
      className?: string;
    };

const JOB_STATUS_STYLES: Record<JobStatus, string> = {
  queued: 'border-white/20 bg-white/5 text-ink/80',
  running: 'border-emerald-400/40 bg-emerald-400/10 text-emerald-300',
  succeeded: 'border-emerald-400/40 bg-emerald-400/10 text-emerald-300',
  failed: 'border-rose-400/45 bg-rose-500/15 text-rose-300',
  cancelled: 'border-amber-400/45 bg-amber-500/15 text-amber-300',
};

const TONE_STYLES: Record<StatusPillTone, string> = {
  neutral: 'border-white/25 bg-white/5 text-ink/80',
  info: 'border-sky-400/50 bg-sky-400/15 text-sky-300',
  success: 'border-emerald-400/50 bg-emerald-400/15 text-emerald-300',
  warning: 'border-amber-400/45 bg-amber-500/15 text-amber-300',
  danger: 'border-rose-400/50 bg-rose-500/15 text-rose-300',
};

export function StatusPill(props: StatusPillProps) {
  const t = useT();

  if (props.status !== undefined) {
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
          'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-0.5 text-xs font-medium',
          JOB_STATUS_STYLES[props.status],
          props.className,
        )}
      >
        {labels[props.status]}
      </span>
    );
  }

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-0.5 text-xs font-medium',
        TONE_STYLES[props.tone],
        props.className,
      )}
    >
      {props.label}
    </span>
  );
}
