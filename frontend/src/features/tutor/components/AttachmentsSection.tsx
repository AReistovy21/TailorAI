// "Sources from your files" in the plan panel: the attached files and folders, editable until the research runs.
import { useState } from 'react';
import { FileText, Folder, Plus, X } from 'lucide-react';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { setPlanAttachments, type ResearchPlan } from '../api';
import { attachmentIds, canEditAttachments, removeAttachment } from '../lib/attachments';
import { AttachmentPicker } from './AttachmentPicker';

const BTN = 'rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50';

interface Props {
  chatId: string;
  plan: ResearchPlan;
  onChange: (plan: ResearchPlan) => void;
}

export function AttachmentsSection({ chatId, plan, onChange }: Props) {
  const t = useT();
  const [picking, setPicking] = useState(false);
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved'>('idle');
  const [error, setError] = useState<string | null>(null);
  const editable = canEditAttachments(plan.status);
  const list = plan.attachments;
  if (!editable && list.length === 0) return null;

  const save = async (next: typeof list) => {
    setStatus('saving');
    setError(null);
    try {
      onChange(await setPlanAttachments(chatId, plan.planId, attachmentIds(next)));
      setStatus('saved');
    } catch (e) {
      setStatus('idle');
      setError(mapDomainErrorMessage(e, t, t.tutor.attError));
    }
  };

  return (
    <section aria-label={t.tutor.attTitle} className="mb-3 rounded-lg border p-3">
      <h4 className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.tutor.attTitle}</h4>
      {list.length === 0 ? <p className="text-xs text-muted-foreground">{t.tutor.attNone}</p> : null}
      <ul className="space-y-1">
        {list.map((a) => (
          <li key={a.entryId} data-testid="attachment" className="flex items-center gap-2 text-xs">
            {a.kind === 'folder' ? <Folder className="size-4 shrink-0" aria-hidden="true" /> : <FileText className="size-4 shrink-0" aria-hidden="true" />}
            <span className="min-w-0 flex-1">
              <span className="block truncate">{a.missing ? t.tutor.attMissing : a.name}</span>
              {a.missing ? null : <span className="block truncate text-muted-foreground">{a.path}</span>}
            </span>
            {editable ? (
              <button
                type="button"
                disabled={status === 'saving'}
                aria-label={t.tutor.attRemove.replace('{name}', a.missing ? t.tutor.attMissing : a.name)}
                onClick={() => void save(removeAttachment(list, a.entryId))}
                className="rounded p-1 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40"
              >
                <X className="size-3.5" aria-hidden="true" />
              </button>
            ) : null}
          </li>
        ))}
      </ul>
      {plan.attachmentCount > 0 ? <p className="mt-1 text-xs text-muted-foreground">{t.tutor.attFiles.replace('{n}', String(plan.attachmentCount))}</p> : null}
      {editable ? (
        <>
          {list.length === 0 ? <p className="mt-1 text-xs text-muted-foreground">{t.tutor.attWebOnly}</p> : null}
          <button type="button" disabled={status === 'saving'} onClick={() => setPicking(true)} className={`${BTN} mt-2 flex items-center gap-1`}>
            <Plus className="size-3.5" aria-hidden="true" />
            {t.tutor.attAdd}
          </button>
        </>
      ) : null}
      <p aria-live="polite" className="mt-1 min-h-4 text-xs text-muted-foreground">
        {status === 'saving' ? t.tutor.attSaving : status === 'saved' ? t.tutor.attSaved : ''}
      </p>
      {error ? <p role="alert" className="text-xs text-destructive">{error}</p> : null}
      {picking ? (
        <AttachmentPicker
          initial={list.filter((a) => !a.missing)}
          onClose={() => setPicking(false)}
          onConfirm={(next) => {
            setPicking(false);
            void save(next);
          }}
        />
      ) : null}
    </section>
  );
}
