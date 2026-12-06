import { zodResolver } from '@hookform/resolvers/zod';
import { X } from 'lucide-react';
import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import type { InferenceProfile } from '@/features/inference-profiles/schemas';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { createProject } from '../api';
import type { Plugin, Project } from '../schemas';

export interface CreateProjectDialogProps {
  plugins: Plugin[];
  pluginsError: string | null;
  profiles: InferenceProfile[];
  profilesError: string | null;
  onClose: () => void;
  onCreated: (project: Project) => void;
}

interface FormValues {
  name: string;
  profileId: string;
  pluginIds: string[];
}

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), select:not([disabled])';
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export function CreateProjectDialog({ plugins, pluginsError, profiles, profilesError, onClose, onCreated }: CreateProjectDialogProps) {
  const t = useT();
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const schema = useMemo(
    () =>
      z.object({
        name: z.string().trim().min(1, t.studio.wizard.nameRequired).max(100),
        profileId: z.string(),
        pluginIds: z.array(z.string()),
      }),
    [t.studio.wizard.nameRequired],
  );
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { name: '', profileId: '', pluginIds: [] } });

  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogRef.current?.querySelector<HTMLElement>('input')?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== 'Tab' || !dialogRef.current) return;
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) return;
      const active = document.activeElement;
      if (event.shiftKey && active === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && active === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      previous?.focus();
    };
  }, [onClose]);

  const submit = handleSubmit(async (values) => {
    setSubmitError(null);
    try {
      const project = await createProject({
        name: values.name.trim(),
        inferenceProfileId: values.profileId || null,
        plugins: values.pluginIds.map((pluginId) => ({ pluginId, enabled: true })),
      });
      onCreated(project);
    } catch {
      setSubmitError(t.studio.wizard.createError);
    }
  });

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className={cn(GLASS_PANEL_CLASS, 'max-h-[90vh] w-full max-w-[640px] overflow-y-auto rounded-[28px] p-6 text-ink shadow-2xl')}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-lg font-semibold">
              {t.studio.wizard.title}
            </h2>
            <p id={descId} className="mt-1 text-xs text-muted">
              {t.studio.wizard.description}
            </p>
          </div>
          <button
            type="button"
            aria-label={t.studio.wizard.close}
            onClick={onClose}
            className="rounded-control border border-white/15 bg-white/5 p-1.5 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={(e) => void submit(e)} noValidate className="mt-5 space-y-6">
          <div>
            <label htmlFor="studio-project-name" className="text-xs font-semibold text-accent">
              {t.studio.wizard.nameLabel}
            </label>
            <input
              id="studio-project-name"
              type="text"
              autoComplete="off"
              aria-invalid={errors.name ? 'true' : undefined}
              className={cn(FIELD, errors.name && 'border-rose-400')}
              {...register('name')}
            />
            {errors.name ? <p className="mt-1.5 text-xs text-danger">{errors.name.message}</p> : null}
            <p className="mt-1.5 text-[11px] leading-relaxed text-faint">{t.studio.wizard.nameHelp}</p>
          </div>

          <div>
            <label htmlFor="studio-project-profile" className="text-xs font-semibold text-accent">
              {t.studio.wizard.profileHeading}
            </label>
            <select id="studio-project-profile" aria-label={t.studio.wizard.profileLabel} className={FIELD} {...register('profileId')}>
              <option value="">{t.studio.wizard.profileNone}</option>
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {p.engine}
                </option>
              ))}
            </select>
            {profilesError ? <p className="mt-1.5 text-xs text-danger">{profilesError}</p> : null}
            <p className="mt-1.5 text-[11px] text-faint">{t.studio.wizard.profileHelp}</p>
          </div>

          <fieldset>
            <legend className="text-xs font-semibold text-accent">
              {t.studio.wizard.pluginsHeading} <span className="font-normal text-muted">{t.studio.wizard.pluginsHelp}</span>
            </legend>
            {pluginsError ? <p className="mt-1.5 text-xs text-danger">{pluginsError}</p> : null}
            {!pluginsError && plugins.length === 0 ? <p className="mt-1.5 text-xs text-muted">{t.studio.wizard.pluginsEmpty}</p> : null}
            <div className="mt-2 grid gap-2 sm:grid-cols-3">
              {plugins.map((p) => (
                <label
                  key={p.pluginId}
                  className="quant-glass-inset flex cursor-pointer items-start gap-2.5 px-3.5 py-2.5 text-xs has-[:checked]:border-accent/60 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent"
                >
                  <input type="checkbox" value={p.pluginId} className="mt-0.5 accent-sky-400" {...register('pluginIds')} />
                  <span>
                    <span className="block font-semibold text-ink">{p.name}</span>
                    <span className="block text-muted">{p.capabilities.join(', ')}</span>
                  </span>
                </label>
              ))}
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-faint">{t.studio.wizard.pluginsNote}</p>
          </fieldset>

          {submitError ? (
            <p role="alert" className="text-xs text-danger">
              {submitError}
            </p>
          ) : null}

          <div className="flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="inline-flex h-9 items-center rounded-control border border-white/20 bg-white/10 px-4 text-xs font-semibold text-ink hover:border-white/35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {t.studio.wizard.cancel}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-9 items-center rounded-control bg-accent px-4 text-xs font-semibold text-page hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {isSubmitting ? t.studio.wizard.creating : t.studio.wizard.create}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
