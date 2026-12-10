import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { CARD, ConfirmDeleteDialog, EmptyState, ErrorLine, Notice, PageHeader } from '@/components/ui/page-kit';
import { listAreas, type Area } from '@/features/study/api';
import { useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { deleteDeck, getSummary, listCards, type Flashcard } from '../api';
import { deckLabel, sortDecks, type DeckInfo } from '../lib';
import { DeckList } from './DeckList';
import { GeneratePanel } from './GeneratePanel';
import { StudyMode } from './StudyMode';

type View = { kind: 'decks' } | { kind: 'study'; cards: Flashcard[]; areaFolderId: string | null } | { kind: 'list'; areaFolderId: string | null };

export function FlashcardsPage() {
  const t = useT();
  const [view, setView] = useState<View>({ kind: 'decks' });
  const [areas, setAreas] = useState<Area[]>([]);
  const [showGenerate, setShowGenerate] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState<DeckInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const summary = useLabQuery(useCallback(getSummary, []), t.errors.forbidden, t.flashcards.loadError);

  useEffect(() => {
    listAreas().then(setAreas, () => undefined);
  }, []);

  const label = (d: DeckInfo) => deckLabel(d.areaFolderId, areas, t.flashcards.noArea);
  const study = async (deck: DeckInfo, dueOnly: boolean) => {
    setError(null);
    try {
      // The API cannot filter "no area", so that deck is filtered here (first 100 cards).
      const r = await listCards({ areaFolderId: deck.areaFolderId ?? undefined, due: dueOnly });
      const cards = deck.areaFolderId ? r.items : r.items.filter((c) => !c.areaFolderId);
      if (cards.length === 0) return setError(t.flashcards.nothingToStudy);
      setView({ kind: 'study', cards, areaFolderId: deck.areaFolderId });
    } catch {
      setError(t.flashcards.loadError);
    }
  };
  // `?area=<folderId|none>` opens the study mode of that deck once (links from the statistics).
  const [params] = useSearchParams();
  const deepLink = useRef(params.get('area'));
  useEffect(() => {
    const target = deepLink.current;
    if (!target || !summary.data) return;
    deepLink.current = null;
    const deck = summary.data.find((d) => (d.areaFolderId ?? 'none') === target);
    if (deck) void study(deck, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [summary.data]);
  const removeDeck = async () => {
    if (!removing) return;
    setBusy(true);
    setRemoveError(null);
    try {
      await deleteDeck(removing.areaFolderId);
      setRemoving(null);
      await summary.refresh();
    } catch {
      setRemoveError(t.flashcards.saveError);
    } finally {
      setBusy(false);
    }
  };
  const back = () => {
    setView({ kind: 'decks' });
    void summary.refresh();
  };

  if (view.kind === 'study') return <div className="p-6"><StudyMode cards={view.cards} areaFolderId={view.areaFolderId} onExit={back} /></div>;
  if (view.kind === 'list') {
    return (
      <div className="space-y-4 p-6">
        <PageHeader title={deckLabel(view.areaFolderId, areas, t.flashcards.noArea)} actions={<Button variant="ghost" size="sm" onClick={back}>{t.flashcards.backToDecks}</Button>} />
        <DeckList areaFolderId={view.areaFolderId} onChanged={() => undefined} />
      </div>
    );
  }
  const decks = sortDecks(summary.data ?? [], label);
  return (
    <div className="space-y-4 p-6">
      <PageHeader
        title={t.flashcards.heading}
        subtitle={t.flashcards.subtitle}
        actions={
          <>
            <Button size="sm" variant="outline" onClick={() => setView({ kind: 'list', areaFolderId: null })}>{t.flashcards.addByHand}</Button>
            <Button size="sm" onClick={() => setShowGenerate((s) => !s)}>{t.flashcards.generate}</Button>
          </>
        }
      />
      {showGenerate ? (
        <GeneratePanel
          areas={areas}
          onDone={(n) => {
            setShowGenerate(false);
            setMessage(t.flashcards.created.replace('{n}', String(n)));
            void summary.refresh();
          }}
        />
      ) : null}
      {message ? <Notice role="status">{message}</Notice> : null}
      {error ? <Notice>{error}</Notice> : null}
      {summary.status === 'error' ? <ErrorLine message={summary.errorMessage ?? t.flashcards.loadError} retryLabel={t.flashcards.retry} onRetry={() => void summary.refresh()} /> : null}
      {summary.status === 'ready' && decks.length === 0 ? <EmptyState title={t.flashcards.empty} description={t.flashcards.emptyHint} /> : null}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {decks.map((d) => (
          <li key={d.areaFolderId ?? 'none'} className={`${CARD} space-y-3`}>
            <div>
              <h2 className="font-title text-lg">{label(d)}</h2>
              <p className="text-xs text-muted-foreground tabular-nums">
                {t.flashcards.totalCount.replace('{n}', String(d.total))} · {t.flashcards.dueCount.replace('{n}', String(d.due))}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={d.due === 0} onClick={() => void study(d, true)}>{t.flashcards.study}</Button>
              <Button size="sm" variant="outline" onClick={() => void study(d, false)}>{t.flashcards.all}</Button>
              <Button size="sm" variant="ghost" onClick={() => setView({ kind: 'list', areaFolderId: d.areaFolderId })}>{t.flashcards.manage}</Button>
              <Button size="sm" variant="ghost" onClick={() => { setRemoveError(null); setRemoving(d); }}>{t.flashcards.deleteDeck}</Button>
            </div>
          </li>
        ))}
      </ul>
      {removing ? (
        <ConfirmDeleteDialog
          title={t.flashcards.deleteDeckTitle}
          body={t.flashcards.deleteDeckBody.replace('{n}', String(removing.total)).replace('{name}', label(removing))}
          confirmLabel={t.flashcards.deleteDeck}
          cancelLabel={t.flashcards.cancel}
          busy={busy}
          failure={removeError}
          onConfirm={() => void removeDeck()}
          onClose={() => setRemoving(null)}
        />
      ) : null}
    </div>
  );
}
