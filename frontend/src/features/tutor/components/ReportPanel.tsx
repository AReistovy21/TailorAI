// Side panel with the finished research report: the Markdown file, a link to the Files section and a copy button.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Copy, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { MarkdownView } from '@/components/ui/MarkdownView';
import { getContent } from '@/features/files/api';
import { useT } from '@/lib/i18n';
import type { ResearchReport } from '../api';

const BTN = 'rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

export function ReportPanel({ report, onClose, version = 0 }: { report: ResearchReport; onClose: () => void; version?: number }) {
  const t = useT();
  const panelRef = useRef<HTMLElement>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [content, setContent] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    panelRef.current?.focus();
    return () => opener?.focus();
  }, []);

  const load = useCallback(() => {
    setState('loading');
    getContent(report.fileId).then(
      (text) => {
        setContent(text);
        setState('ready');
      },
      () => setState('error'),
    );
    // version changes when an answer is appended: the Markdown file changed, load it again
  }, [report.fileId, version]);

  useEffect(load, [load]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <aside
      ref={panelRef}
      role="dialog"
      aria-label={t.tutor.reportLabel}
      tabIndex={-1}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose();
      }}
      className="fixed inset-0 z-40 overflow-y-auto bg-background p-4 text-sm focus:outline-none md:static md:inset-auto md:z-auto md:w-[26rem] md:shrink-0 md:border-l"
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.reportLabel}</span>
        <button type="button" aria-label={t.tutor.planClose} onClick={onClose} className="rounded p-1 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>
      <h3 className="mb-2 font-medium">{report.title}</h3>
      <div className="mb-3 flex flex-wrap gap-2">
        <Link to={`/files?open=${encodeURIComponent(report.fileId)}`} className={BTN}>{t.tutor.reportOpenInFiles}</Link>
        <button type="button" disabled={state !== 'ready'} onClick={() => void copy()} className={`${BTN} flex items-center gap-1 disabled:opacity-50`}>
          <Copy className="size-3.5" aria-hidden="true" />
          {copied ? t.tutor.reportCopied : t.tutor.reportCopy}
        </button>
      </div>
      {state === 'loading' ? <p role="status" className="text-muted-foreground">{t.tutor.reportLoading}</p> : null}
      {state === 'error' ? (
        <div role="alert" className="flex flex-col items-start gap-2 text-destructive">
          <p>{t.tutor.reportLoadError}</p>
          <button type="button" onClick={load} className={BTN}>{t.tutor.reportRetry}</button>
        </div>
      ) : null}
      {state === 'ready' ? <MarkdownView content={content} /> : null}
    </aside>
  );
}
