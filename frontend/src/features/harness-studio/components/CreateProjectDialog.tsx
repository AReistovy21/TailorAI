import { zodResolver } from '@hookform/resolvers/zod';
import { X } from 'lucide-react';
import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import { listEngines } from '@/features/engines/api';
import { listAllModelDownloads } from '@/features/downloads/api';
import { buildModelFilePath, type ModelDownloadRead } from '@/features/downloads/schemas';
import { createInferenceProfile } from '@/features/inference-profiles/api';
import type { InferenceProfile } from '@/features/inference-profiles/schemas';
import { checkCompatibility } from '@/features/machines/api';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { createProject } from '../api';
import { type Plugin, type Project, SOURCE_KINDS, type SourceKind } from '../schemas';
import { Combobox } from './Combobox';

export interface CreateProjectDialogProps {
  projects: Project[];
  plugins: Plugin[];
  pluginsError: string | null;
  profiles: InferenceProfile[];
  profilesError: string | null;
  onClose: () => void;
  onCreated: (project: Project) => void;
}

interface FormValues {
  name: string;
  engine: string;
  modelDownloadId: string;
  kind: SourceKind;
  repository: string;
  branch: string;
  pluginIds: string[];
}

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), select:not([disabled])';
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const REPO_PATTERN = /^[\w.-]+\/[\w.-]+$/;
const URL_PATTERN = /^(https:\/\/|ssh:\/\/|git@)\S+$/;
// GitHub and Bitbucket are chosen as the location, not as plugin tiles.
const LOCATION_PLUGINS = new Set(['github', 'bitbucket']);
const TILE_COLORS: Record<string, string> = { aws: 'bg-orange-500', azure: 'bg-sky-500', mcp: 'bg-emerald-500' };

const fetchEngines = async () => (await listEngines()).items.filter((e) => e.installed);
const fetchDownloads = async () => (await listAllModelDownloads()).items.filter((d) => d.status === 'succeeded');
const gb = (bytes: number | null) => (bytes === null ? '' : ` · ${(bytes / 1e9).toFixed(1)} GB`);
const modelLabel = (d: ModelDownloadRead) => `${buildModelFilePath(d)}${gb(d.sizeBytes)}`;

export function CreateProjectDialog({ projects, plugins, pluginsError, profiles, profilesError, onClose, onCreated }: CreateProjectDialogProps) {
  const t = useT();
  const w = t.studio.wizard;
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const createdProfiles = useRef(new Map<string, string>());
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [savedQuery, setSavedQuery] = useState('');
  const [compat, setCompat] = useState<{ engine: string; ok: Set<string> } | null>(null);
  const engines = useLabQuery(fetchEngines, t.errors.forbidden, w.enginesError);
  const downloads = useLabQuery(fetchDownloads, t.errors.forbidden, w.modelsError);

  const schema = useMemo(
    () =>
      z
        .object({
          name: z.string().trim().min(1, w.nameRequired).max(100),
          engine: z.string().min(1, w.engineRequired),
          modelDownloadId: z.string(),
          kind: z.enum(SOURCE_KINDS),
          repository: z.string().trim(),
          branch: z.string().trim().max(100),
          pluginIds: z.array(z.string()),
        })
        .superRefine((v, ctx) => {
          if (v.kind === 'github' || v.kind === 'bitbucket') {
            if (!REPO_PATTERN.test(v.repository)) ctx.addIssue({ code: 'custom', path: ['repository'], message: w.repositoryRequired });
          } else if (v.kind === 'other' && !URL_PATTERN.test(v.repository)) {
            ctx.addIssue({ code: 'custom', path: ['repository'], message: w.urlRequired });
          }
        }),
    [w.nameRequired, w.engineRequired, w.repositoryRequired, w.urlRequired],
  );
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: '', engine: '', modelDownloadId: '', kind: 'local', repository: '', branch: '', pluginIds: [] },
  });
  const engine = watch('engine');
  const modelDownloadId = watch('modelDownloadId');
  const kind = watch('kind');
  const pluginIds = watch('pluginIds');

  const allDownloads = useMemo(() => downloads.data ?? [], [downloads.data]);
  const downloadLabels = useMemo(() => new Map(allDownloads.map((d) => [d.id, modelLabel(d)])), [allDownloads]);

  useEffect(() => {
    if (!engine || allDownloads.length === 0) return;
    let cancelled = false;
    void Promise.all(
      allDownloads.map((d) =>
        checkCompatibility({ engine, weightFile: buildModelFilePath(d) })
          .then((c) => c.enabled)
          .catch(() => false),
      ),
    ).then((flags) => {
      if (!cancelled) setCompat({ engine, ok: new Set(allDownloads.filter((_, i) => flags[i]).map((d) => d.id)) });
    });
    return () => {
      cancelled = true;
    };
  }, [engine, allDownloads]);

  const checking = Boolean(engine) && compat?.engine !== engine;
  const modelOptions = allDownloads
    .filter((d) => d.id === modelDownloadId || (compat?.engine === engine && compat.ok.has(d.id)))
    .map((d) => ({ value: d.id, label: modelLabel(d) }));

  const engineOf = (project: Project) => profiles.find((p) => p.id === project.inferenceProfileId)?.engine ?? '';
  const sourceText = (project: Project) => (project.source ? w.sourceKinds[project.source.kind] : w.sourceKinds.local);
  const savedRows = projects
    .map((p) => ({ project: p, parts: [engineOf(p), p.modelDownloadId ? downloadLabels.get(p.modelDownloadId) : undefined, sourceText(p)].filter(Boolean) as string[] }))
    .filter((r) => `${r.project.name} ${r.parts.join(' ')}`.toLowerCase().includes(savedQuery.trim().toLowerCase()));

  const prefillFrom = (project: Project) => {
    setValue('engine', engineOf(project));
    setValue('modelDownloadId', project.modelDownloadId ?? '');
    setValue('kind', project.source?.kind ?? 'local');
    setValue('repository', project.source?.repository ?? '');
    setValue('branch', project.source?.branch ?? '');
    setValue('pluginIds', project.plugins.filter((p) => p.enabled).map((p) => p.pluginId));
  };

  const tiles = plugins.filter((p) => !LOCATION_PLUGINS.has(p.pluginId));
  const togglePlugin = (id: string) =>
    setValue('pluginIds', pluginIds.includes(id) ? pluginIds.filter((x) => x !== id) : [...pluginIds, id]);

  async function profileIdFor(engineName: string): Promise<string> {
    const existing = profiles.find((p) => p.engine === engineName)?.id ?? createdProfiles.current.get(engineName);
    if (existing) return existing;
    const created = await createInferenceProfile({ name: `${engineName} default`, engine: engineName });
    createdProfiles.current.set(engineName, created.id);
    return created.id;
  }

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
      const withRepo = values.kind !== 'local';
      const project = await createProject({
        name: values.name.trim(),
        inferenceProfileId: await profileIdFor(values.engine),
        modelDownloadId: values.modelDownloadId || null,
        source: { kind: values.kind, repository: withRepo ? values.repository : null, branch: withRepo && values.branch ? values.branch : null },
        plugins: values.pluginIds.map((pluginId) => ({ pluginId, enabled: true, tools: {} })),
      });
      onCreated(project);
    } catch (error) {
      setSubmitError(mapDomainErrorMessage(error, t, w.createError));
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
        className={cn(GLASS_PANEL_CLASS, 'max-h-[90vh] w-full max-w-[720px] overflow-y-auto rounded-[28px] p-6 text-ink shadow-2xl')}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-lg font-semibold">
              {w.title}
            </h2>
            <p id={descId} className="mt-1 text-xs text-muted">
              {w.description}
            </p>
          </div>
          <button
            type="button"
            aria-label={w.close}
            onClick={onClose}
            className="rounded-control border border-white/15 bg-white/5 p-1.5 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-5">
          <input
            type="search"
            aria-label={w.searchLabel}
            placeholder={w.searchPlaceholder}
            value={savedQuery}
            onChange={(e) => setSavedQuery(e.target.value)}
            className={FIELD + ' mt-0'}
          />
          <div className="quant-glass-inset mt-2 max-h-32 overflow-y-auto p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-accent">{w.savedHeading}</p>
            {projects.length === 0 ? <p className="mt-2 text-xs text-muted">{w.savedEmpty}</p> : null}
            {projects.length > 0 && savedRows.length === 0 ? <p className="mt-2 text-xs text-muted">{w.savedNoMatch}</p> : null}
            <ul className="mt-1">
              {savedRows.map(({ project, parts }) => (
                <li key={project.id}>
                  <button
                    type="button"
                    onClick={() => prefillFrom(project)}
                    className="flex w-full flex-wrap gap-x-3 rounded-lg px-2 py-1.5 text-left text-xs hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <span className="text-ink">{project.name}</span>
                    <span className="text-muted">{parts.join(' · ')}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <p className="mt-4 text-[11px] text-faint">{w.newSetup}</p>

        <form onSubmit={(e) => void submit(e)} noValidate className="mt-2 space-y-5">
          <div>
            <label htmlFor="studio-project-name" className="text-xs font-semibold text-accent">
              {w.nameLabel}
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
            <p className="mt-1.5 text-[11px] leading-relaxed text-faint">{w.nameHelp}</p>
          </div>

          <div>
            <Combobox
              label={w.engineLabel}
              placeholder={w.enginePlaceholder}
              emptyText={engines.status === 'ready' ? w.noEngines : w.noOptions}
              options={(engines.data ?? []).map((e) => ({ value: e.name, label: e.version && e.version !== 'unversioned' ? `${e.name} · v${e.version}` : e.name, hint: w.engineInstalled }))}
              value={engine}
              invalid={Boolean(errors.engine)}
              onChange={(v) => {
                setValue('engine', v, { shouldValidate: Boolean(errors.engine) });
                setValue('modelDownloadId', '');
              }}
            />
            {errors.engine ? <p className="mt-1.5 text-xs text-danger">{errors.engine.message}</p> : null}
            {engines.errorMessage ? <p className="mt-1.5 text-xs text-danger">{engines.errorMessage}</p> : null}
          </div>

          {engine ? (
            <div>
              <Combobox
                label={w.modelLabel}
                placeholder={w.modelPlaceholder}
                emptyText={checking ? w.checking : w.noModels}
                options={modelOptions}
                value={modelDownloadId}
                onChange={(v) => setValue('modelDownloadId', v)}
              />
              {downloads.errorMessage ? <p className="mt-1.5 text-xs text-danger">{downloads.errorMessage}</p> : null}
              <p className="mt-1.5 text-[11px] text-faint">{checking ? w.checking : w.modelHint}</p>
            </div>
          ) : null}

          <fieldset>
            <legend className="text-xs font-semibold text-accent">{w.locationLabel}</legend>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {SOURCE_KINDS.map((k) => (
                <label
                  key={k}
                  className="quant-glass-inset flex cursor-pointer items-center gap-2 px-3 py-2.5 text-xs text-ink has-[:checked]:border-accent/60 has-[:checked]:bg-accent/10 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent"
                >
                  <input type="radio" value={k} className="accent-sky-400" {...register('kind')} />
                  {w.sourceKinds[k]}
                </label>
              ))}
            </div>
            {kind === 'local' ? <p className="quant-glass-inset mt-2 px-3.5 py-2.5 text-xs text-muted">{w.localHelp}</p> : null}
            {kind !== 'local' ? (
              <div className="mt-2 grid gap-2 sm:grid-cols-[2fr_1fr]">
                <div>
                  <label htmlFor="studio-project-repo" className="text-xs text-muted">
                    {kind === 'other' ? w.urlLabel : w.repositoryLabel}
                  </label>
                  <input
                    id="studio-project-repo"
                    type="text"
                    autoComplete="off"
                    aria-invalid={errors.repository ? 'true' : undefined}
                    placeholder={kind === 'other' ? 'https://gitlab.com/owner/name.git' : 'owner/name'}
                    className={cn(FIELD, errors.repository && 'border-rose-400')}
                    {...register('repository')}
                  />
                  {errors.repository ? <p className="mt-1.5 text-xs text-danger">{errors.repository.message}</p> : null}
                </div>
                <div>
                  <label htmlFor="studio-project-branch" className="text-xs text-muted">
                    {w.branchLabel}
                  </label>
                  <input id="studio-project-branch" type="text" autoComplete="off" className={FIELD} {...register('branch')} />
                </div>
              </div>
            ) : null}
          </fieldset>

          <div role="group" aria-label={`${w.pluginsHeading} (${w.pluginsHelp})`}>
            <p className="text-xs font-semibold text-accent">
              {w.pluginsHeading} <span className="font-normal text-muted">{w.pluginsHelp}</span>
            </p>
            {pluginsError ? <p className="mt-1.5 text-xs text-danger">{pluginsError}</p> : null}
            {profilesError ? <p className="mt-1.5 text-xs text-danger">{profilesError}</p> : null}
            {!pluginsError && tiles.length === 0 ? <p className="mt-1.5 text-xs text-muted">{w.pluginsEmpty}</p> : null}
            <div className="mt-2 flex flex-wrap gap-2">
              {tiles.map((p) => (
                <button
                  key={p.pluginId}
                  type="button"
                  aria-label={p.name}
                  title={p.name}
                  aria-pressed={pluginIds.includes(p.pluginId)}
                  onClick={() => togglePlugin(p.pluginId)}
                  className={cn(
                    'flex h-11 w-11 items-center justify-center rounded-xl border-2 border-transparent text-xs font-bold text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                    TILE_COLORS[p.pluginId] ?? 'bg-slate-500',
                    pluginIds.includes(p.pluginId) ? 'border-white' : 'opacity-60 hover:opacity-100',
                  )}
                >
                  <span aria-hidden="true">{p.name.slice(0, 2).toUpperCase()}</span>
                </button>
              ))}
            </div>
          </div>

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
              {w.cancel}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-9 items-center rounded-control bg-accent px-4 text-xs font-semibold text-page hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              {isSubmitting ? w.creating : w.create}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
