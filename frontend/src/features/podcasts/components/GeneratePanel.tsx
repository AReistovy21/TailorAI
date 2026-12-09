import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Notice } from '@/components/ui/page-kit';
import { listSourceFiles } from '@/features/files/api';
import { SourcePicker } from '@/features/study/components/SourcePicker';
import type { SourceItem } from '@/features/study/lib';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { generatePodcast, type Length, type Style } from '../api';

function Chips<T extends string>({ label, value, options, onChange, disabled }: { label: string; value: T; options: [T, string][]; onChange: (v: T) => void; disabled: boolean }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-2 text-xs">
      {label}
      {options.map(([v, text]) => (
        <Button key={v} size="sm" type="button" variant={v === value ? 'default' : 'outline'} aria-pressed={v === value} disabled={disabled} onClick={() => onChange(v)}>{text}</Button>
      ))}
    </div>
  );
}

/** Generate a podcast script from files/folders with the user's model. */
export function GeneratePanel({ onDone }: { onDone: () => void }) {
  const t = useT();
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [style, setStyle] = useState<Style>('lesson');
  const [length, setLength] = useState<Length>('medium');
  const [busy, setBusy] = useState(false);
  const [aiMissing, setAiMissing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    listSourceFiles().then((r) => live && setSources(r), () => undefined);
    return () => {
      live = false;
    };
  }, []);

  const submit = async () => {
    setError(null);
    setAiMissing(false);
    if (selected.length === 0) return setError(t.podcasts.selectError);
    setBusy(true);
    try {
      await generatePodcast({ noteIds: selected, style, length });
      onDone();
    } catch (e) {
      if (e instanceof ApiError && e.code === 'ai_not_configured') setAiMissing(true);
      else if (e instanceof ApiError && e.code === 'no_sources') setError(t.podcasts.noSources);
      else setError(mapDomainErrorMessage(e, t, t.podcasts.generateError));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label={t.podcasts.generate} className="space-y-3 rounded-xl border bg-card p-4">
      <h2 className="font-title text-lg">{t.podcasts.generate}</h2>
      <SourcePicker legend={t.podcasts.sources} items={sources} areaPath="" patterns={['material', 'dispens']} selected={selected} onChange={setSelected} disabled={busy} listOnly />
      <Chips label={t.podcasts.styleLabel} value={style} onChange={setStyle} disabled={busy} options={[['lesson', t.podcasts.lesson], ['dialogue', t.podcasts.dialogue]]} />
      <Chips label={t.podcasts.lengthLabel} value={length} onChange={setLength} disabled={busy} options={[['short', t.podcasts.short], ['medium', t.podcasts.medium], ['long', t.podcasts.long]]} />
      {aiMissing ? (
        <Notice>
          {t.exams.aiNotConfiguredPrefix} <Link to="/settings" className="text-foreground underline underline-offset-2">{t.exams.aiNotConfiguredLink}</Link>
        </Notice>
      ) : null}
      {error ? <Notice>{error}</Notice> : null}
      {busy ? <Notice role="status">{t.podcasts.generating} {t.podcasts.busyHint}</Notice> : null}
      <Button size="sm" disabled={busy} onClick={() => void submit()}>{busy ? t.podcasts.generating : t.podcasts.generateButton}</Button>
    </section>
  );
}
