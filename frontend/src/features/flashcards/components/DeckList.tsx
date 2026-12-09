import { useCallback, useState } from 'react';
import { Button } from '@/components/ui/button';
import { ConfirmDeleteDialog, EmptyState, ErrorLine, Notice } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { createCard, deleteCard, listCards, updateCard, type Flashcard } from '../api';

/** Cards of one deck: add by hand, edit in place, delete with confirmation. */
export function DeckList({ areaFolderId, onChanged }: { areaFolderId: string | null; onChanged: () => void }) {
  const t = useT();
  const query = useLabQuery(
    useCallback(async () => {
      const r = await listCards({ areaFolderId: areaFolderId ?? undefined });
      return areaFolderId ? r.items : r.items.filter((c) => !c.areaFolderId);
    }, [areaFolderId]),
    t.errors.forbidden,
    t.flashcards.loadError,
  );
  const [front, setFront] = useState('');
  const [back, setBack] = useState('');
  const [editing, setEditing] = useState<Flashcard | null>(null);
  const [removing, setRemoving] = useState<Flashcard | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (fn: () => Promise<unknown>, after: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      after();
      await query.refresh();
      onChanged();
    } catch {
      setError(t.flashcards.saveError);
    } finally {
      setBusy(false);
    }
  };
  const valid = (f: string, b: string) => f.trim() !== '' && b.trim() !== '' && f.length <= 500 && b.length <= 2000;

  if (query.status === 'error') return <ErrorLine message={query.errorMessage ?? t.flashcards.loadError} retryLabel={t.flashcards.retry} onRetry={() => void query.refresh()} />;
  const cards = query.data ?? [];
  const input = 'lh-input w-full rounded-lg border bg-background px-2 py-1 text-sm outline-none focus:ring-1 focus:ring-ring';
  return (
    <div className="space-y-4">
      <form
        className="space-y-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (valid(front, back)) void run(() => createCard({ front: front.trim(), back: back.trim(), areaFolderId }), () => { setFront(''); setBack(''); });
        }}
      >
        <input value={front} onChange={(e) => setFront(e.target.value)} maxLength={500} placeholder={t.flashcards.front} aria-label={t.flashcards.front} className={input} />
        <textarea value={back} onChange={(e) => setBack(e.target.value)} maxLength={2000} rows={2} placeholder={t.flashcards.back} aria-label={t.flashcards.back} className={input} />
        <Button type="submit" size="sm" disabled={busy || !valid(front, back)}>{t.flashcards.add}</Button>
      </form>
      {error ? <Notice>{error}</Notice> : null}
      {query.status === 'ready' && cards.length === 0 ? <EmptyState title={t.flashcards.deckEmpty} description={t.flashcards.deckEmptyHint} /> : null}
      <ul className="space-y-2">
        {cards.map((c) => (
          <li key={c.id} className="rounded-lg border p-3 text-sm">
            {editing?.id === c.id ? (
              <div className="space-y-2">
                <input value={editing.front} onChange={(e) => setEditing({ ...editing, front: e.target.value })} maxLength={500} aria-label={t.flashcards.front} className={input} />
                <textarea value={editing.back} onChange={(e) => setEditing({ ...editing, back: e.target.value })} maxLength={2000} rows={3} aria-label={t.flashcards.back} className={input} />
                <div className="flex gap-2">
                  <Button size="sm" disabled={busy || !valid(editing.front, editing.back)} onClick={() => void run(() => updateCard(c.id, { front: editing.front.trim(), back: editing.back.trim() }), () => setEditing(null))}>{t.flashcards.save}</Button>
                  <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>{t.flashcards.cancel}</Button>
                </div>
              </div>
            ) : (
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-medium">{c.front}</p>
                  <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{c.back}</p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button size="xs" variant="ghost" onClick={() => setEditing(c)}>{t.flashcards.edit}</Button>
                  <Button size="xs" variant="ghost" onClick={() => setRemoving(c)}>{t.flashcards.delete}</Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
      {removing ? (
        <ConfirmDeleteDialog
          title={t.flashcards.deleteTitle}
          body={removing.front}
          confirmLabel={t.flashcards.delete}
          cancelLabel={t.flashcards.cancel}
          busy={busy}
          failure={error}
          onConfirm={() => void run(() => deleteCard(removing.id), () => setRemoving(null))}
          onClose={() => setRemoving(null)}
        />
      ) : null}
    </div>
  );
}
