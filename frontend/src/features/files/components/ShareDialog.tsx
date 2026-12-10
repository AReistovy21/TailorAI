import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { ErrorLine, Notice } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { addShare, listShares, permSchema, revokeShare, type FileRead, type Share } from '../api';
import { fileErrorMessage } from '../errors';

const formSchema = z.object({ email: z.string().trim().email(), perm: permSchema });
type FormValues = z.infer<typeof formSchema>;

/** Invite by email with a permission, and revoke. The success message is the same whether or not the account exists. */
export function ShareDialog({ entry, onClose }: { entry: FileRead; onClose: () => void }) {
  const t = useT();
  const s = t.files.share;
  const [shares, setShares] = useState<Share[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const { register, handleSubmit, reset, formState } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: { email: '', perm: 'r' },
  });

  const load = useCallback(() => {
    listShares(entry.id)
      .then(setShares)
      .catch((e: unknown) => setError(fileErrorMessage(e, t, s.loadError)));
  }, [entry.id, t, s.loadError]);

  useEffect(() => titleRef.current?.focus(), []);
  useEffect(load, [load]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const invite = handleSubmit(async (v) => {
    setError(null);
    setSent(false);
    try {
      await addShare(entry.id, v.email, v.perm);
      setSent(true);
      reset({ email: '', perm: v.perm });
      load();
    } catch (e) {
      setError(fileErrorMessage(e, t, s.inviteError));
    }
  });

  const revoke = async (share: Share) => {
    setError(null);
    try {
      await revokeShare(entry.id, share.id);
      setSent(false);
      load();
    } catch (e) {
      setError(fileErrorMessage(e, t, s.revokeError));
    }
  };

  const permLabel = { r: s.permR, w: s.permW, rw: s.permRW };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="share-dialog-title"
        onClick={(e) => e.stopPropagation()}
        className="w-[30rem] max-w-[calc(100vw-2rem)] rounded-xl border bg-card p-5 shadow-xl"
      >
        <h2 id="share-dialog-title" ref={titleRef} tabIndex={-1} className="text-sm font-semibold outline-none">
          {s.title}
        </h2>
        <p className="mt-1 truncate text-xs text-muted-foreground">{entry.name}</p>
        <form onSubmit={(e) => void invite(e)} noValidate className="mt-3 space-y-2">
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-0 flex-1 space-y-1">
              <label htmlFor="share-email" className="text-xs font-medium">{s.emailLabel}</label>
              {/* native input: the shared Input does not forward refs (React 18), which register() needs */}
              <input
                id="share-email"
                type="email"
                autoComplete="off"
                aria-invalid={!!formState.errors.email}
                className="h-9 w-full rounded-md border bg-transparent px-3 text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive"
                {...register('email')}
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="share-perm" className="text-xs font-medium">{s.permLabel}</label>
              <select
                id="share-perm"
                className="h-9 rounded-md border bg-transparent px-2 text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                {...register('perm')}
              >
                <option value="r">{s.permR}</option>
                <option value="w">{s.permW}</option>
                <option value="rw">{s.permRW}</option>
              </select>
            </div>
            <Button type="submit" size="sm" disabled={formState.isSubmitting}>{s.invite}</Button>
          </div>
          {formState.errors.email ? <Notice>{s.emailInvalid}</Notice> : null}
          {sent ? <Notice role="status">{s.invited}</Notice> : null}
        </form>
        <div className="mt-4 max-h-56 overflow-y-auto">
          {error ? (
            <ErrorLine message={error} retryLabel={t.common.retry} onRetry={load} />
          ) : shares === null ? (
            <p role="status" className="text-xs text-muted-foreground">{t.files.loading}</p>
          ) : shares.length === 0 ? (
            <p className="text-xs text-muted-foreground">{s.noShares}</p>
          ) : (
            <ul aria-label={s.listLabel} className="flex flex-col gap-1">
              {shares.map((share) => (
                <li key={share.id} className="flex items-center justify-between gap-2 text-sm">
                  <span className="min-w-0 flex-1 truncate">
                    {share.name ?? share.email} <span className="text-xs text-muted-foreground">· {permLabel[share.perm]}</span>
                  </span>
                  {share.pending ? <span className="shrink-0 rounded-full border px-2 text-xs">{s.pending}</span> : null}
                  <Button variant="ghost" size="xs" aria-label={`${s.revoke} ${share.email}`} onClick={() => void revoke(share)}>
                    {s.revoke}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="mt-4 flex justify-end">
          <Button variant="ghost" size="sm" onClick={onClose}>{s.close}</Button>
        </div>
      </div>
    </div>
  );
}
