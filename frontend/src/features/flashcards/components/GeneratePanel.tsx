import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Notice } from '@/components/ui/page-kit';
import { listSourceFiles } from '@/features/files/api';
import { SourcePicker } from '@/features/study/components/SourcePicker';
import type { Area } from '@/features/study/api';
import type { SourceItem } from '@/features/study/lib';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { generateCards } from '../api';

/** Generate cards from files/folders with the user's model. */
export function GeneratePanel({ areas, onDone }: { areas: Area[]; onDone: (created: number) => void }) {
  const t = useT();
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [areaId, setAreaId] = useState('');
  const [countInput, setCountInput] = useState('10');
  const [busy, setBusy] = useState(false);
  const [aiMissing, setAiMissing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const area = areas.find((a) => a.folderId === areaId);

  useEffect(() => {
    let live = true;
    listSourceFiles().then((r) => live && setSources(r), () => undefined);
    return () => {
      live = false;
    };
  }, []);

  const submit = async () => {
    const count = Number.parseInt(countInput, 10);
    setError(null);
    setAiMissing(false);
    if (selected.length === 0) return setError(t.flashcards.selectError);
    if (!(count >= 1 && count <= 30)) return setError(t.flashcards.countError);
    setBusy(true);
    try {
      const r = await generateCards({ noteIds: selected, count, ...(areaId ? { areaFolderId: areaId } : {}) });
      onDone(r.created);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'ai_not_configured') setAiMissing(true);
      else if (e instanceof ApiError && e.code === 'no_sources') setError(t.flashcards.noSources);
      else setError(mapDomainErrorMessage(e, t, t.flashcards.generateError));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label={t.flashcards.generate} className="space-y-3 rounded-xl border bg-card p-4">
      <h2 className="font-title text-lg">{t.flashcards.generate}</h2>
      <label className="flex items-center gap-2 text-xs">
        {t.flashcards.area}
        <select value={areaId} onChange={(e) => setAreaId(e.target.value)} disabled={busy} className="rounded-lg border bg-background px-2 py-1 text-xs">
          <option value="">{t.flashcards.noArea}</option>
          {areas.map((a) => <option key={a.folderId} value={a.folderId}>{a.name}</option>)}
        </select>
      </label>
      <SourcePicker legend={t.flashcards.sources} items={sources} areaPath={area?.path ?? ''} patterns={['material', 'dispens']} selected={selected} onChange={setSelected} disabled={busy} listOnly />
      <label className="flex items-center gap-2 text-xs">
        {t.flashcards.count}
        <input type="number" min={1} max={30} value={countInput} onChange={(e) => setCountInput(e.target.value)} disabled={busy} className="lh-input w-20 rounded-lg border bg-background px-2 py-1 text-xs" />
      </label>
      {aiMissing ? (
        <Notice>
          {t.exams.aiNotConfiguredPrefix} <Link to="/settings" className="text-foreground underline underline-offset-2">{t.exams.aiNotConfiguredLink}</Link>
        </Notice>
      ) : null}
      {error ? <Notice>{error}</Notice> : null}
      {busy ? <Notice role="status">{t.flashcards.generating}</Notice> : null}
      <Button size="sm" disabled={busy} onClick={() => void submit()}>{busy ? t.flashcards.generating : t.flashcards.generateButton}</Button>
    </section>
  );
}
