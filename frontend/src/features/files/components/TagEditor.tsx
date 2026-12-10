import { X } from 'lucide-react';
import { useEffect, useState, type KeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Notice } from '@/components/ui/page-kit';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { listTags, setFileTags, suggestFileTags } from '../api';

const MAX_TAGS = 12;

/** Same rule as the backend: trim, lowercase, collapse spaces. */
export const normalizeTag = (raw: string): string => raw.trim().toLowerCase().replace(/\s+/g, ' ');

/**
 * Tags of one file. `tags` is the full list returned by the API (stored + folder-derived);
 * a tag of a folder ancestor is shown muted and cannot be removed.
 */
export function TagEditor({ entryId, tags, folderNames, onChange }: {
  entryId: string;
  tags: string[];
  folderNames: string[];
  onChange: (tags: string[]) => void;
}) {
  const t = useT();
  const [draft, setDraft] = useState('');
  const [known, setKnown] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  useEffect(() => {
    listTags().then((items) => setKnown(items.map((i) => i.tag))).catch(() => setKnown([]));
  }, []);

  const folderTags = tags.filter((x) => folderNames.map(normalizeTag).includes(x));
  const own = tags.filter((x) => !folderTags.includes(x));

  const save = async (next: string[]) => {
    setBusy(true);
    setError(null);
    try {
      onChange(await setFileTags(entryId, next));
    } catch (e) {
      setError(mapDomainErrorMessage(e, t, t.tags.saveError));
    } finally {
      setBusy(false);
    }
  };

  const add = () => {
    const tag = normalizeTag(draft);
    setDraft('');
    if (tag === '' || tags.includes(tag) || own.length >= MAX_TAGS) return;
    void save([...own, tag]);
  };

  const onKey = (e: KeyboardEvent) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    add();
  };

  const suggest = async () => {
    setBusy(true);
    setError(null);
    setAiNotConfigured(false);
    try {
      onChange(await suggestFileTags(entryId));
    } catch (e) {
      if (e instanceof ApiError && e.code === 'ai_not_configured') setAiNotConfigured(true);
      else setError(mapDomainErrorMessage(e, t, t.tags.suggestError));
    } finally {
      setBusy(false);
    }
  };

  const options = known.filter((k) => !tags.includes(k));

  return (
    <div aria-label={t.tags.editorLabel} role="group" className="mx-auto mb-3 flex max-w-3xl flex-col gap-1.5">
      <div className="flex items-center gap-1.5">
        <Input
          value={draft}
          maxLength={30}
          list={`tag-options-${entryId}`}
          aria-label={t.tags.inputLabel}
          placeholder={t.tags.inputPlaceholder}
          disabled={busy}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKey}
          className="h-7 w-48 text-xs"
        />
        <datalist id={`tag-options-${entryId}`}>
          {options.map((o) => <option key={o} value={o} />)}
        </datalist>
        <Button type="button" variant="outline" size="xs" disabled={busy} onClick={() => void suggest()}>
          {busy ? t.tags.suggesting : t.tags.suggest}
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {folderTags.map((tag) => (
          <span key={`f-${tag}`} title={t.tags.folderTag} className="rounded-full border border-dashed px-2 py-0.5 text-[11px] text-muted-foreground/70">{tag}</span>
        ))}
        {own.map((tag) => (
          <span key={tag} className="flex items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-[11px]">
            {tag}
            <button
              type="button"
              aria-label={`${t.tags.remove} ${tag}`}
              disabled={busy}
              onClick={() => void save(own.filter((x) => x !== tag))}
              className="text-muted-foreground hover:text-foreground"
            >
              <X className="size-3" aria-hidden />
            </button>
          </span>
        ))}
      </div>
      {aiNotConfigured ? (
        <Notice>
          {t.tags.aiNotConfiguredPrefix}{' '}
          <Link to="/settings" className="underline underline-offset-2">{t.tags.aiNotConfiguredLink}</Link>
        </Notice>
      ) : null}
      {error ? <Notice>{error}</Notice> : null}
    </div>
  );
}
