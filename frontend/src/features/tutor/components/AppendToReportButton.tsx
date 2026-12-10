// Under a follow-up answer in research mode: appends the answer to the chat's report, then links to the report panel.
import { useState } from 'react';
import { Check, FilePlus, Loader2 } from 'lucide-react';
import { ApiError } from '@/lib/http';
import { mapErrorCodeMessage, useT } from '@/lib/i18n';
import { appendToReport } from '../api';

const BTN =
  'flex w-fit items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60';

interface Props {
  chatId: string;
  messageId: string;
  appended: boolean;
  onAppended: (messageId: string) => void;
  onOpenReport: () => void;
}

export function AppendToReportButton({ chatId, messageId, appended, onAppended, onOpenReport }: Props) {
  const t = useT();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const click = async () => {
    setPending(true);
    setError(null);
    try {
      await appendToReport(chatId, messageId);
      onAppended(messageId);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : null;
      if (code === 'already_appended') onAppended(messageId);
      setError(mapErrorCodeMessage(code, t, t.tutor.researchFailed));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      {appended ? (
        <>
          <button type="button" disabled className={BTN}>
            <Check className="size-3.5" aria-hidden="true" />
            {t.tutor.appendedToReport}
          </button>
          <button type="button" onClick={onOpenReport} className="text-xs underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            {t.tutor.appendOpenReport}
          </button>
        </>
      ) : (
        <button type="button" disabled={pending} onClick={() => void click()} className={BTN}>
          {pending ? <Loader2 className="size-3.5 animate-spin" aria-hidden="true" /> : <FilePlus className="size-3.5" aria-hidden="true" />}
          {pending ? t.tutor.appending : t.tutor.appendToReport}
        </button>
      )}
      <span aria-live="polite" role="status" className="sr-only">
        {pending ? t.tutor.appending : appended ? t.tutor.appendedToReport : ''}
      </span>
      {error ? (
        <p role="alert" className="w-full text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
