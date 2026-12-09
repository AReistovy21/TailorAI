import { useT } from '@/lib/i18n';

/** Filter chips: "Tutti" plus one chip per tag; one tag at a time. */
export function TagBar({ tags, active, onPick }: { tags: string[]; active: string | null; onPick: (tag: string | null) => void }) {
  const t = useT();
  if (tags.length === 0) return null;
  const chip = (label: string, value: string | null) => (
    <button
      key={label}
      type="button"
      aria-pressed={active === value}
      onClick={() => onPick(value)}
      className={`rounded-full border px-2 py-0.5 text-[11px] transition-colors hover:bg-accent ${active === value ? 'bg-accent text-foreground' : 'text-muted-foreground'}`}
    >
      {label}
    </button>
  );
  return (
    <div role="group" aria-label={t.tags.filterLabel} className="flex flex-wrap gap-1">
      {chip(t.tags.all, null)}
      {tags.map((tag) => chip(tag, tag))}
    </div>
  );
}

/** Small read-only chips for a row: at most 3, then "+n". */
export function TagChips({ tags, max = 3 }: { tags: string[]; max?: number }) {
  if (tags.length === 0) return null;
  return (
    <span className="flex shrink-0 gap-1">
      {tags.slice(0, max).map((tag) => (
        <span key={tag} className="rounded-full bg-muted px-1.5 text-[10px] text-muted-foreground">{tag}</span>
      ))}
      {tags.length > max ? <span className="text-[10px] text-muted-foreground">+{tags.length - max}</span> : null}
    </span>
  );
}
