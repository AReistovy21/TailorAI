// The plan in the transcript: a compact ".md file" chip that opens the plan panel.
import { FileText } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { ResearchPlan } from '../api';

export function PlanChip({ plan, onOpen }: { plan: ResearchPlan; onOpen: () => void }) {
  const t = useT();
  const name = `${plan.title}.md`;
  const draft = plan.status === 'draft';
  return (
    <button
      type="button"
      data-testid="plan-chip"
      aria-label={`${t.tutor.planOpen}: ${name}`}
      title={name}
      onClick={onOpen}
      className="flex w-fit max-w-full items-center gap-2 rounded-lg border bg-card px-3 py-2 text-left text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <FileText className="size-5 shrink-0" aria-hidden="true" />
      <span className="min-w-0 max-w-[16rem] truncate font-medium">{name}</span>
      <span data-testid="plan-chip-status" className={cn('shrink-0 rounded-full px-2 py-0.5 text-xs', draft ? 'bg-muted' : 'bg-accent')}>
        {draft ? t.tutor.planDraft : t.tutor.planApproved}
      </span>
    </button>
  );
}
