import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { listAllModelDownloads } from '@/features/downloads/api';
import { buildModelFilePath } from '@/features/downloads/schemas';
import { listInferenceProfiles } from '@/features/inference-profiles/api';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { deleteProject, deleteSecret, getHooks, getProject, listPlugins, updateProject, writeSecret } from '../api';
import { AddPluginDialog } from './AddPluginDialog';
import { PluginPermissionsDialog } from './PluginPermissionsDialog';
import type { HooksDoc, Plugin, Project } from '../schemas';

const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const SECONDARY = `${BUTTON} border border-white/20 bg-white/10 text-ink`;
const LINK = 'text-xs font-semibold hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const LABEL = 'text-[11px] font-semibold uppercase tracking-wider text-accent';

interface Loaded {
  project: Project;
  plugins: Plugin[];
  hooks: HooksDoc | null;
  profiles: { id: string; label: string }[];
  models: { id: string; label: string }[];
}

async function load(projectId: string): Promise<Loaded> {
  const [project, plugins, hooks, profiles, downloads] = await Promise.all([
    getProject(projectId),
    listPlugins(),
    getHooks(projectId).catch(() => null),
    listInferenceProfiles(100, 0),
    listAllModelDownloads(),
  ]);
  return {
    project,
    plugins,
    hooks,
    profiles: profiles.items.map((p) => ({ id: p.id, label: `${p.name} · ${p.engine}` })),
    models: downloads.items.filter((d) => d.status === 'succeeded').map((d) => ({ id: d.id, label: buildModelFilePath(d) })),
  };
}

interface FormValues {
  name: string;
  inferenceProfileId: string;
  modelDownloadId: string;
  enabled: string[];
}

export interface ProjectSettingsPanelProps {
  projectId: string;
  onProjectChanged: (project: Project) => void;
  onDeleted: () => void;
}

export function ProjectSettingsPanel({ projectId, onProjectChanged, onDeleted }: ProjectSettingsPanelProps) {
  const t = useT();
  const fetcher = useCallback(() => load(projectId), [projectId]);
  const query = useLabQuery(fetcher, t.errors.forbidden, t.studio.settings.loadError);

  if (query.status === 'loading' && !query.data) return <p className="text-xs text-muted">{t.studio.settings.loading}</p>;
  if (!query.data) {
    return (
      <p role="alert" className="text-xs text-danger">
        {query.errorMessage ?? t.studio.settings.loadError}
      </p>
    );
  }
  return <SettingsForm initial={query.data} onProjectChanged={onProjectChanged} onDeleted={onDeleted} />;
}

function SettingsForm({ initial, onProjectChanged, onDeleted }: { initial: Loaded; onProjectChanged: (p: Project) => void; onDeleted: () => void }) {
  const t = useT();
  const s = t.studio.settings;
  const [project, setProject] = useState(initial.project);
  const [plugins, setPlugins] = useState(initial.plugins);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [secretError, setSecretError] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ pluginId: string; name: string } | null>(null);
  const [secretValue, setSecretValue] = useState('');
  const [permissionsFor, setPermissionsFor] = useState<Plugin | null>(null);
  const closePermissions = useCallback(() => setPermissionsFor(null), []);
  const [addingPlugin, setAddingPlugin] = useState(false);
  const closeAddPlugin = useCallback(() => setAddingPlugin(false), []);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const schema = useMemo(
    () =>
      z.object({
        name: z.string().trim().min(1, s.nameRequired).max(100, s.nameRequired),
        inferenceProfileId: z.string(),
        modelDownloadId: z.string(),
        enabled: z.array(z.string()),
      }),
    [s.nameRequired],
  );
  const defaults = (p: Project): FormValues => ({
    name: p.name,
    inferenceProfileId: p.inferenceProfileId ?? '',
    modelDownloadId: p.modelDownloadId ?? '',
    enabled: p.plugins.filter((r) => r.enabled).map((r) => r.pluginId),
  });
  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors, isDirty, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: defaults(initial.project) });
  const enabled = watch('enabled');

  const submit = handleSubmit(async (values) => {
    setNotice(null);
    const known = new Set(plugins.map((p) => p.pluginId));
    const refs = [
      ...project.plugins.filter((r) => !known.has(r.pluginId)),
      ...plugins.filter((p) => values.enabled.includes(p.pluginId) || project.plugins.some((r) => r.pluginId === p.pluginId)).map((p) => ({ pluginId: p.pluginId, enabled: values.enabled.includes(p.pluginId), tools: project.plugins.find((r) => r.pluginId === p.pluginId)?.tools ?? {} })),
    ];
    try {
      const saved = await updateProject(project.id, {
        name: values.name.trim(),
        inferenceProfileId: values.inferenceProfileId || null,
        modelDownloadId: values.modelDownloadId || null,
        plugins: refs,
      });
      setProject(saved);
      reset(defaults(saved));
      onProjectChanged(saved);
      setNotice({ ok: true, text: s.saved });
    } catch (error) {
      setNotice({ ok: false, text: mapDomainErrorMessage(error, t, s.saveError) });
    }
  });

  async function changeSecret(plugin: Plugin, name: string, action: 'write' | 'remove') {
    setSecretError(null);
    try {
      if (action === 'write') await writeSecret(plugin.pluginId, name, secretValue);
      else await deleteSecret(plugin.pluginId, name);
      const secretsSet = action === 'write' ? [...new Set([...plugin.secretsSet, name])] : plugin.secretsSet.filter((n) => n !== name);
      setPlugins((all) => all.map((p) => (p.pluginId === plugin.pluginId ? { ...p, secretsSet } : p)));
      setEditing(null);
    } catch (error) {
      setSecretError(mapDomainErrorMessage(error, t, s.secretError.replace('{name}', name)));
    } finally {
      setSecretValue('');
    }
  }

  async function remove() {
    setDeleteError(null);
    try {
      await deleteProject(project.id);
      onDeleted();
    } catch (error) {
      setDeleteError(mapDomainErrorMessage(error, t, s.deleteError));
    }
  }

  const location = project.source && project.source.kind !== 'local' ? `${t.studio.wizard.sourceKinds[project.source.kind]} · ${project.source.repository ?? ''}` : s.locationLocal;
  const toggle = (id: string) => setValue('enabled', enabled.includes(id) ? enabled.filter((x) => x !== id) : [...enabled, id], { shouldDirty: true });

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
      <GlassPanel className="rounded-[28px]">
        <h2 className="text-lg font-semibold text-ink">{s.heading}</h2>
        <form id="studio-settings-form" onSubmit={(e) => void submit(e)} noValidate className="mt-4 space-y-4">
          <div>
            <label htmlFor="studio-set-name" className={LABEL}>
              {s.nameLabel}
            </label>
            <input id="studio-set-name" autoComplete="off" aria-invalid={errors.name ? 'true' : undefined} className={cn(FIELD, errors.name && 'border-rose-400')} {...register('name')} />
            {errors.name ? <p className="mt-1.5 text-xs text-danger">{errors.name.message}</p> : null}
          </div>
          <div>
            <label htmlFor="studio-set-location" className={LABEL}>
              {s.locationLabel}
            </label>
            <input id="studio-set-location" readOnly value={location} className={FIELD} />
            <p className="mt-1.5 text-[11px] text-faint">{s.locationHelp}</p>
          </div>
          <p className={LABEL}>{s.inferenceHeading}</p>
          <div>
            <label htmlFor="studio-set-profile" className="text-xs text-muted">
              {s.profileLabel}
            </label>
            <select id="studio-set-profile" className={FIELD} {...register('inferenceProfileId')}>
              <option value="">{s.profileNone}</option>
              {initial.profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="studio-set-model" className="text-xs text-muted">
              {s.modelLabel}
            </label>
            <select id="studio-set-model" className={FIELD} {...register('modelDownloadId')}>
              <option value="">{s.modelNone}</option>
              {initial.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>
          {notice ? (
            <p role={notice.ok ? 'status' : 'alert'} className={cn('text-xs', notice.ok ? 'text-emerald-300' : 'text-danger')}>
              {notice.text}
            </p>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <button type="submit" disabled={isSubmitting || !isDirty} className={`${BUTTON} bg-accent text-page`}>
              {isSubmitting ? s.saving : s.save}
            </button>
            <button type="button" disabled={!isDirty} onClick={() => reset(defaults(project))} className={SECONDARY}>
              {s.discard}
            </button>
            {isDirty ? <span className="text-xs text-amber-300">{s.unsaved}</span> : null}
          </div>
        </form>

        <div className="mt-8 rounded-2xl border border-rose-400/70 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-400">{s.dangerHeading}</p>
          <p className="mt-2 text-sm font-semibold text-ink">{s.deleteTitle}</p>
          <p className="mt-1 text-xs text-muted">{s.deleteBody}</p>
          {confirmingDelete ? (
            <div role="alertdialog" aria-label={s.deleteTitle} className="mt-3 space-y-2">
              <p className="text-xs text-ink">{s.deleteConfirmText.replace('{name}', project.name)}</p>
              <div className="flex gap-2">
                <button type="button" onClick={() => void remove()} className={`${BUTTON} bg-red-700/85 text-white`}>
                  {s.deleteConfirm}
                </button>
                <button type="button" onClick={() => setConfirmingDelete(false)} className={SECONDARY}>
                  {s.deleteCancel}
                </button>
              </div>
            </div>
          ) : (
            <button type="button" onClick={() => setConfirmingDelete(true)} className={`${BUTTON} mt-3 border border-rose-400/80 text-rose-300`}>
              {s.deleteButton}
            </button>
          )}
          {deleteError ? (
            <p role="alert" className="mt-2 text-xs text-danger">
              {deleteError}
            </p>
          ) : null}
        </div>
      </GlassPanel>

      <GlassPanel className="rounded-[28px]">
        <div className="flex items-center justify-between gap-3">
          <h2 className={LABEL}>
            {s.pluginsHeading} <span className="font-normal normal-case text-muted">{s.pluginsHelp}</span>
          </h2>
          <button type="button" onClick={() => setAddingPlugin(true)} className={SECONDARY}>
            {s.addPlugin.button}
          </button>
        </div>
        {addingPlugin ? (
          <AddPluginDialog
            onClose={closeAddPlugin}
            onRemoteChanged={() => void listPlugins().then(setPlugins)}
            onAdded={(plugin) => setPlugins((all) => (all.some((p) => p.pluginId === plugin.pluginId) ? all : [...all, plugin]))}
          />
        ) : null}
        {permissionsFor ? (
          <PluginPermissionsDialog
            project={project}
            plugin={permissionsFor}
            onClose={closePermissions}
            onSaved={(saved) => {
              setProject(saved);
              onProjectChanged(saved);
            }}
          />
        ) : null}
        {plugins.length === 0 ? <p className="mt-3 text-xs text-muted">{s.pluginsEmpty}</p> : null}
        <ul className="mt-3 space-y-3">
          {plugins.map((plugin) => (
            <li key={plugin.pluginId} className="quant-glass-inset p-3 text-xs">
              <label className="flex cursor-pointer items-center justify-between gap-3 text-sm font-semibold text-ink">
                {plugin.name}
                <input
                  type="checkbox"
                  aria-label={s.toggleLabel.replace('{name}', plugin.name)}
                  form="studio-settings-form"
                  checked={enabled.includes(plugin.pluginId)}
                  onChange={() => toggle(plugin.pluginId)}
                  className="h-4 w-4 accent-sky-400"
                />
              </label>
              {enabled.includes(plugin.pluginId) && plugin.nodes.length > 0 ? (
                <button type="button" onClick={() => setPermissionsFor(plugin)} className={`${LINK} mt-2 text-accent`}>
                  {s.permissions.button}
                </button>
              ) : null}
              {plugin.requiredSecrets.length > 0 ? <p className="mt-2 text-[11px] font-semibold uppercase tracking-wider text-muted">{s.secretsHeading}</p> : null}
              <ul className="mt-1 space-y-2">
                {plugin.requiredSecrets.map((name) => {
                  const isSet = plugin.secretsSet.includes(name);
                  const isEditing = editing?.pluginId === plugin.pluginId && editing.name === name;
                  return (
                    <li key={name}>
                      <div className="flex items-center justify-between gap-2">
                        <span>
                          <span className="font-mono text-ink">{name}</span>{' '}
                          <span className="text-muted">{isSet ? s.secretIsSet : s.secretIsMissing}</span>
                        </span>
                        <span className="flex gap-3">
                          <button
                            type="button"
                            aria-label={(isSet ? s.secretReplace : s.secretSet).replace('{name}', name)}
                            onClick={() => {
                              setEditing({ pluginId: plugin.pluginId, name });
                              setSecretValue('');
                            }}
                            className={`${LINK} text-accent`}
                          >
                            {isSet ? s.secretReplace.replace('{name}', '').trim() : s.secretSet.replace('{name}', '').trim()}
                          </button>
                          {isSet ? (
                            <button type="button" aria-label={s.secretRemove.replace('{name}', name)} onClick={() => void changeSecret(plugin, name, 'remove')} className={`${LINK} text-rose-400`}>
                              {s.secretRemove.replace('{name}', '').trim()}
                            </button>
                          ) : null}
                        </span>
                      </div>
                      {isEditing ? (
                        <div className="mt-2 flex items-end gap-2">
                          <div className="flex-1">
                            <label htmlFor={`secret-${plugin.pluginId}-${name}`} className="sr-only">
                              {s.secretValueLabel.replace('{name}', name)}
                            </label>
                            <input
                              id={`secret-${plugin.pluginId}-${name}`}
                              type="password"
                              autoComplete="new-password"
                              value={secretValue}
                              onChange={(e) => setSecretValue(e.target.value)}
                              className={cn(FIELD, 'mt-0')}
                            />
                          </div>
                          <button type="button" disabled={secretValue.length === 0} onClick={() => void changeSecret(plugin, name, 'write')} className={`${BUTTON} bg-accent text-page`}>
                            {s.secretSave}
                          </button>
                          <button type="button" onClick={() => { setEditing(null); setSecretValue(''); }} className={SECONDARY}>
                            {s.secretCancel}
                          </button>
                        </div>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
        </ul>
        {secretError ? (
          <div role="alert" className="mt-3 rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">
            <p className="font-semibold">{s.secretErrorTitle}</p>
            <p className="mt-1 text-muted">{secretError}</p>
          </div>
        ) : null}
        <p className="mt-3 rounded-2xl border border-amber-300/70 px-4 py-3 text-xs text-muted">{s.secretsNote}</p>

        <h2 className={`${LABEL} mt-8`}>
          {s.hooksHeading} <span className="font-normal normal-case text-muted">{s.hooksHelp}</span>
        </h2>
        {initial.hooks === null ? <p role="alert" className="mt-3 text-xs text-danger">{s.hooksError}</p> : null}
        {initial.hooks?.hooks.length === 0 ? <p className="mt-3 text-xs text-muted">{s.hooksEmpty}</p> : null}
        <ul className="mt-3 space-y-2">
          {initial.hooks?.hooks.map((hook, i) => (
            <li key={`${hook.event}-${i}`} className="quant-glass-inset px-3 py-2 font-mono text-xs text-ink">
              {hook.event} <span className="text-muted">→ {hook.type}</span>
            </li>
          ))}
        </ul>
      </GlassPanel>
    </div>
  );
}
