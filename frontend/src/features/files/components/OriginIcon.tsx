import { Laptop } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';

export type OriginKind = 'local' | 'drive';

function GoogleDriveTriangle({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className={cn('h-3.5 w-3.5', className)}
    >
      <path d="M8.5 3.5h7l6 10.5-3.5 6H6l-3.5-6 6-10.5Z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M8.5 3.5 15 14.5M15.5 3.5 9 14.5M2.5 14h19" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

/**
 * Icon indicating whether an item lives locally on this computer or on Google Drive.
 */
export function OriginIcon({ origin, className }: { origin: OriginKind; className?: string }) {
  const t = useT();
  const label = origin === 'drive' ? t.notes.originDrive : t.notes.originLocal;

  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={cn('inline-flex shrink-0 items-center text-muted-foreground', className)}
    >
      {origin === 'drive' ? (
        <GoogleDriveTriangle className="text-amber-400" />
      ) : (
        <Laptop className="h-3.5 w-3.5" aria-hidden="true" />
      )}
    </span>
  );
}
