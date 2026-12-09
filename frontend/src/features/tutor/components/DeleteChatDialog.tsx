// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/delete-session-dialog.tsx; see NOTICE.md.
// The destructive confirmation. No "remove graph traces" box: tutor chats leave no graph traces.
import { useEffect, useRef, useState } from 'react';
import { useT } from '@/lib/i18n';
import type { Chat } from '../api';

export function DeleteChatDialog({
  chat,
  onClose,
  onConfirm,
}: {
  chat: Pick<Chat, 'id' | 'title'> | null;
  onClose: () => void;
  onConfirm: (id: string) => Promise<void>;
}) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!chat) {
      setBusy(false);
      setFailure(null);
      return;
    }
    cancelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !busy) onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [chat, busy, onClose]);

  if (!chat) return null;

  const run = async () => {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      await onConfirm(chat.id);
      onClose();
    } catch {
      setFailure(t.tutor.deleteFailed);
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-background/80"
      onClick={() => {
        if (!busy) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t.tutor.deleteChat}
        data-testid="delete-session-dialog"
        onClick={(e) => e.stopPropagation()}
        className="w-[32rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl"
      >
        <h2 className="text-sm font-semibold text-destructive">{t.tutor.deleteDialogHeading}</h2>
        <div className="mt-1.5">
          <code data-testid="session-name-code" className="font-mono text-sm text-foreground">
            {chat.title}
          </code>
        </div>
        <p className="mt-2 text-sm text-muted-foreground">{t.tutor.deleteDialogBody}</p>
        {failure ? (
          <div role="alert" data-testid="delete-failure" className="mt-3 rounded-sm border border-border/60 px-3 py-2 text-xs">
            <span className="text-foreground">{failure}</span>
          </div>
        ) : null}
        <div className="mt-4 flex justify-end gap-2">
          <button
            ref={cancelRef}
            type="button"
            data-testid="delete-cancel"
            onClick={onClose}
            disabled={busy}
            className="rounded-sm px-3 py-1.5 text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-40"
          >
            {t.common.cancel}
          </button>
          <button
            type="button"
            data-testid="delete-confirm"
            onClick={() => void run()}
            disabled={busy}
            className="rounded-sm border border-destructive/50 bg-destructive/10 px-3 py-1.5 text-xs text-destructive transition-colors hover:bg-destructive/20 disabled:opacity-40"
          >
            {busy ? t.tutor.deleting : t.tutor.deleteConfirm}
          </button>
        </div>
      </div>
    </div>
  );
}
