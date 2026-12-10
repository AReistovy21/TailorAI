// The finished research in the transcript: a ".md file" chip that opens the report panel.
import { FileText } from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { ResearchReport } from '../api';

export function ReportChip({ report, onOpen }: { report: ResearchReport; onOpen: () => void }) {
  const t = useT();
  const name = report.title.endsWith('.md') ? report.title : `${report.title}.md`;
  return (
    <button
      type="button"
      data-testid="report-chip"
      aria-label={`${t.tutor.reportOpen}: ${name}`}
      title={name}
      onClick={onOpen}
      className="flex w-fit max-w-full items-center gap-2 rounded-lg border bg-card px-3 py-2 text-left text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <FileText className="size-5 shrink-0" aria-hidden="true" />
      <span className="min-w-0 max-w-[16rem] truncate font-medium">{name}</span>
      <span className="shrink-0 rounded-full bg-accent px-2 py-0.5 text-xs">{t.tutor.reportBadge}</span>
    </button>
  );
}
