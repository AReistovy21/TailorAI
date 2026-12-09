import { useCallback, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { CARD, ConfirmDeleteDialog, EmptyState, ErrorLine, Notice, PageHeader } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { deletePodcast, getPodcast, listPodcasts, type Podcast, type PodcastSummary } from '../api';
import { GeneratePanel } from './GeneratePanel';
import { Player } from './Player';

export function PodcastsPage() {
  const t = useT();
  const list = useLabQuery(useCallback(async () => (await listPodcasts()).items, []), t.errors.forbidden, t.podcasts.loadError);
  const [showGenerate, setShowGenerate] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState<Podcast | null>(null);
  const [removing, setRemoving] = useState<PodcastSummary | null>(null);
  const [busy, setBusy] = useState(false);

  const play = async (p: PodcastSummary) => {
    setError(null);
    try {
      setPlaying(await getPodcast(p.id));
    } catch {
      setError(t.podcasts.loadError);
    }
  };
  const remove = async () => {
    if (!removing) return;
    setBusy(true);
    try {
      await deletePodcast(removing.id);
      setRemoving(null);
      void list.refresh();
    } catch {
      setError(t.podcasts.loadError);
      setRemoving(null);
    } finally {
      setBusy(false);
    }
  };

  if (playing) return <div className="p-6"><Player podcast={playing} onBack={() => setPlaying(null)} /></div>;
  const items = list.data ?? [];
  return (
    <div className="space-y-4 p-6">
      <PageHeader title={t.podcasts.heading} subtitle={t.podcasts.subtitle} actions={<Button size="sm" onClick={() => setShowGenerate((s) => !s)}>{t.podcasts.generate}</Button>} />
      {showGenerate ? (
        <GeneratePanel
          onDone={() => {
            setShowGenerate(false);
            setMessage(t.podcasts.created);
            void list.refresh();
          }}
        />
      ) : null}
      {message ? <Notice role="status">{message}</Notice> : null}
      {error ? <Notice>{error}</Notice> : null}
      {list.status === 'error' ? <ErrorLine message={list.errorMessage ?? t.podcasts.loadError} retryLabel={t.podcasts.retry} onRetry={() => void list.refresh()} /> : null}
      {list.status === 'ready' && items.length === 0 ? <EmptyState title={t.podcasts.empty} description={t.podcasts.emptyHint} /> : null}
      <ul className="space-y-2">
        {items.map((p) => (
          <li key={p.id} className={`${CARD} flex items-center justify-between gap-3`}>
            <div>
              <h2 className="font-title text-base">{p.title}</h2>
              <p className="text-xs text-muted-foreground">
                {t.podcasts[p.style]} · {t.podcasts[p.length]} · {new Date(p.createdAt).toLocaleDateString()}
              </p>
            </div>
            <div className="flex gap-2">
              <Button size="sm" onClick={() => void play(p)}>{t.podcasts.play}</Button>
              <Button size="sm" variant="ghost" aria-label={`${t.podcasts.delete} ${p.title}`} onClick={() => setRemoving(p)}><Trash2 className="h-4 w-4" /></Button>
            </div>
          </li>
        ))}
      </ul>
      {removing ? (
        <ConfirmDeleteDialog title={t.podcasts.deleteTitle} body={removing.title} confirmLabel={t.podcasts.delete} cancelLabel={t.podcasts.cancel} busy={busy} failure={null} onConfirm={() => void remove()} onClose={() => setRemoving(null)} />
      ) : null}
    </div>
  );
}
