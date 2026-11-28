import { X } from 'lucide-react';
import { useEffect, useId, useRef } from 'react';
import { GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { formatProfileOptionsSummary } from '../format';
import type { InferenceProfile } from '../schemas';

export interface DeleteProfileDialogProps {
  profile: InferenceProfile | null;
  isDeleting: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function DeleteProfileDialog({
  profile,
  isDeleting,
  onConfirm,
  onCancel,
}: DeleteProfileDialogProps) {
  const t = useT();
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const cancelButtonRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!profile) {
      return undefined;
    }

    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;

    cancelButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !isDeleting) {
        event.preventDefault();
        onCancel();
        return;
      }

      if (event.key === 'Tab' && dialogRef.current) {
        const focusables = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
        );
        if (focusables.length === 0) {
          event.preventDefault();
          return;
        }
        const first = focusables[0]!;
        const last = focusables[focusables.length - 1]!;
        const active = document.activeElement;

        if (event.shiftKey) {
          if (active === first || !dialogRef.current.contains(active)) {
            event.preventDefault();
            last.focus();
          }
        } else if (active === last || !dialogRef.current.contains(active)) {
          event.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      previousFocusRef.current?.focus();
    };
  }, [profile, isDeleting, onCancel]);

  if (!profile) {
    return null;
  }

  const configSummary = formatProfileOptionsSummary(profile, t, 'dialog');

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget && !isDeleting) {
          onCancel();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className={cn(
          GLASS_PANEL_CLASS,
          'w-full max-w-[540px] overscroll-contain rounded-[26px] p-6 text-ink shadow-2xl',
        )}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 id={titleId} className="text-base font-semibold text-ink">
              {t.inferenceProfiles.deleteDialog.title}
            </h2>
            <p translate="no" className="mt-1 truncate text-[12.5px] font-medium text-ink">
              {profile.name} · {profile.engine}
            </p>
          </div>
          <button
            type="button"
            disabled={isDeleting}
            aria-label={t.inferenceProfiles.deleteDialog.closeAria}
            onClick={onCancel}
            className="rounded-control border border-white/15 bg-white/5 p-1.5 text-muted transition-colors hover:border-white/30 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <p id={descId} className="mt-2.5 text-xs leading-relaxed text-muted">
          {t.inferenceProfiles.deleteDialog.description}
        </p>

        <div className="mt-4 rounded-xl border border-amber-400/40 bg-amber-400/10 px-3.5 py-2.5">
          <p className="text-[11px] font-semibold text-amber-300">
            {t.inferenceProfiles.deleteDialog.configLabel}
          </p>
          <p translate="no" className="mt-1 break-words font-mono text-[11.5px] text-amber-200/90">
            {configSummary}
          </p>
        </div>

        <div className="mt-5 flex items-center justify-between gap-3">
          <button
            ref={cancelButtonRef}
            type="button"
            disabled={isDeleting}
            onClick={onCancel}
            className="inline-flex h-9 items-center justify-center rounded-control border border-white/20 bg-white/10 px-4 text-xs font-semibold text-ink transition-colors hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {t.common.cancel}
          </button>
          <button
            type="button"
            disabled={isDeleting}
            onClick={onConfirm}
            className="inline-flex h-9 items-center justify-center rounded-control border border-rose-300/80 bg-red-700/85 px-4 text-xs font-semibold text-white transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
          >
            {isDeleting
              ? t.inferenceProfiles.deleteDialog.deletingButton
              : t.inferenceProfiles.deleteDialog.confirmButton}
          </button>
        </div>
      </div>
    </div>
  );
}
