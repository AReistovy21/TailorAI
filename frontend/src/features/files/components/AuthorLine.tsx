import { getLocale, useLanguage, useT } from '@/lib/i18n';
import type { UserRef } from '../api';

/** "Added by A" and "Modified <date> by B" in small muted text (second line on narrow screens). */
export function AuthorLine({ createdBy, modifiedBy, updatedAt }: { createdBy?: UserRef | null; modifiedBy?: UserRef | null; updatedAt: string }) {
  const t = useT();
  const { language } = useLanguage();
  if (!createdBy && !modifiedBy) return null;
  const date = new Intl.DateTimeFormat(getLocale(language), { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(updatedAt));
  return (
    <span className="block text-[11px] text-muted-foreground/80">
      {createdBy ? `${t.files.share.addedBy} ${createdBy.name}` : ''}
      {createdBy && modifiedBy ? ' · ' : ''}
      {modifiedBy ? `${t.files.share.modified} ${date} ${t.files.share.by} ${modifiedBy.name}` : ''}
    </span>
  );
}
