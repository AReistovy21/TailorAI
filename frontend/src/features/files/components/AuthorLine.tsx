import { getLocale, useLanguage, useT } from '@/lib/i18n';
import type { UserRef } from '../api';

/** "Added by A on <date>" in small muted text; the date is omitted when the API gives none. */
export function AuthorLine({ createdBy, createdAt }: { createdBy?: UserRef | null; createdAt?: string }) {
  const t = useT();
  const { language } = useLanguage();
  if (!createdBy) return null;
  const date = createdAt
    ? new Intl.DateTimeFormat(getLocale(language), { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(createdAt))
    : null;
  return (
    <span className="block text-[11px] text-muted-foreground/80">
      {`${t.files.share.addedBy} ${createdBy.name}`}
      {date ? ` ${t.files.share.on} ${date}` : ''}
    </span>
  );
}
