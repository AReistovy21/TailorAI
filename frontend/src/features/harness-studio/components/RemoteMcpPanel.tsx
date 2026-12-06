import { zodResolver } from '@hookform/resolvers/zod';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { addRemoteMcp, deleteRemoteMcp, listRemoteMcp, listToolPolicies, refreshRemoteMcp, saveToolPolicies } from '../api';
import { MODES, type Mode, type ToolKind } from '../permissions';
import { buildRemoteSchema, type RemoteFormValues, slugify } from '../remoteMcp';
import type { RemoteMcp, ToolPolicy } from '../schemas';
import { ConfirmDialog } from './ConfirmDialog';

const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const SECONDARY = `${BUTTON} border border-white/20 bg-white/10 text-ink`;
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const LABEL = 'block text-[11px] font-semibold uppercase tracking-wider text-accent';
const GROUPS: ToolKind[] = ['read', 'write', 'destructive'];
const GROUP_COLOR: Record<ToolKind, string> = { read: 'text-emerald-300', write: 'text-amber-300', destructive: 'text-rose-300' };
const SELECTED: Record<Mode, string> = {
  allow: 'border-emerald-300/70 bg-gradient-to-b from-emerald-400/30 to-emerald-500/10 font-bold text-emerald-200',
  ask: 'border-amber-300/70 bg-gradient-to-b from-amber-400/30 to-amber-500/10 font-bold text-amber-200',
  deny: 'border-rose-300/70 bg-gradient-to-b from-rose-400/30 to-rose-500/10 font-bold text-rose-200',
};
const UNSELECTED = 'border-white/15 bg-white/5 text-muted';
const fill = (s: string, vars: Record<string, string | number>) => Object.entries(vars).reduce((acc, [k, x]) => acc.replace(`{${k}}`, String(x)), s);

function useRemoteError() {
  const t = useT();
  const r = t.studio.settings.addPlugin.remote;
  return (error: unknown) => {
    const known = error instanceof ApiError ? r.errors[error.code] : undefined;
    return known ?? mapDomainErrorMessage(error, t, r.genericError);
  };
}

function ServerCard({ server, onChanged, onDeleted }: { server: RemoteMcp; onChanged: (s: RemoteMcp) => void; onDeleted: () => void }) {
  const t = useT();
  const r = t.studio.settings.addPlugin.remote;
  const p = t.studio.settings.permissions;
  const errorText = useRemoteError();
  const [saved, setSaved] = useState<ToolPolicy[] | null>(null);
  const [draft, setDraft] = useState<Record<string, Mode>>({});
  const [busy, setBusy] = useState<'refresh' | 'save' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  const load = useCallback(async () => {
    try {
      setSaved(await listToolPolicies(server.pluginId));
    } catch (e) {
      setError(errorText(e));
      setSaved([]);
    }
  }, [server.pluginId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    void load();
  }, [load]);

  const modeLabels: Record<Mode, string> = { allow: p.allow, ask: p.ask, deny: p.deny };
  const rows = saved ?? [];
  const decision = (tool: ToolPolicy): Mode => draft[tool.name] ?? tool.decision;
  const changed = rows.filter((tool) => decision(tool) !== tool.decision);
  const counts = MODES.map((m) => rows.filter((tool) => decision(tool) === m).length);
  const groupTitle: Record<ToolKind, string> = { read: p.groupRead, write: p.groupWrite, destructive: p.groupDestructive };
  const groupHint: Record<ToolKind, string> = { read: p.groupReadHint, write: p.groupWriteHint, destructive: p.groupDestructiveHint };

  async function run(kind: 'refresh' | 'save', action: () => Promise<void>) {
    setError(null);
    setNotice(null);
    setBusy(kind);
    try {
      await action();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  }
  const refresh = () =>
    run('refresh', async () => {
      onChanged(await refreshRemoteMcp(server.pluginId));
      setDraft({});
      await load();
    });
  const save = () =>
    run('save', async () => {
      setSaved(await saveToolPolicies(server.pluginId, changed.map((tool) => ({ name: tool.name, decision: decision(tool) }))));
      setDraft({});
      setNotice(r.saved);
    });
  const remove = async () => {
    setConfirming(false);
    setError(null);
    try {
      await deleteRemoteMcp(server.pluginId);
      onDeleted();
    } catch (e) {
      setError(errorText(e));
    }
  };

  function onRadioKey(event: React.KeyboardEvent<HTMLDivElement>, name: string, mode: Mode) {
    const step = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0;
    if (step === 0) return;
    event.preventDefault();
    const idx = (MODES.indexOf(mode) + step + MODES.length) % MODES.length;
    setDraft((d) => ({ ...d, [name]: MODES[idx] as Mode }));
    const group = event.currentTarget;
    queueMicrotask(() => group.querySelectorAll<HTMLElement>('[role="radio"]')[idx]?.focus());
  }

  return (
    <li className="quant-glass-inset space-y-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
            {server.name}
            <span className="rounded-full border border-emerald-300/50 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">{r.connected}</span>
          </h3>
          <p className="mt-1 text-xs text-muted">
            <code className="font-mono text-ink">{server.host}</code> · {fill(r.serverInfo, { header: server.authHeader, n: server.toolCount })}
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" disabled={busy !== null} onClick={() => void refresh()} className={SECONDARY}>
            {busy === 'refresh' ? r.refreshing : r.refresh}
          </button>
          <button type="button" onClick={() => setConfirming(true)} className={`${BUTTON} border border-rose-400/60 text-rose-300`}>
            {r.delete}
          </button>
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-ink">{r.toolsHeading}</h3>
        <p className="mt-1 text-xs text-muted">{fill(r.toolsHint, { host: server.host })}</p>
      </div>
      {saved !== null && rows.length === 0 ? <p className="text-xs text-muted">{r.noTools}</p> : null}
      {GROUPS.map((kind) => {
        const inGroup = rows.filter((tool) => tool.kind === kind);
        if (inGroup.length === 0) return null;
        return (
          <section key={kind}>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider">
              <span className={GROUP_COLOR[kind]}>{groupTitle[kind]}</span> <span className="font-normal normal-case text-muted">{groupHint[kind]}</span>
            </h4>
            <ul className="mt-2 space-y-2">
              {inGroup.map((tool) => {
                const mode = decision(tool);
                return (
                  <li key={tool.name} className="flex flex-wrap items-center gap-3 rounded-control border border-white/10 px-3 py-2 text-xs">
                    <span className="w-48 break-all font-mono text-ink">{tool.name}</span>
                    <span className="min-w-0 flex-1 text-muted">{tool.description}</span>
                    <span className={cn('rounded border border-current px-1.5 py-0.5 text-[10px] font-semibold uppercase', GROUP_COLOR[kind])}>{groupTitle[kind]}</span>
                    <div role="radiogroup" aria-label={tool.name} className="flex gap-1.5" onKeyDown={(e) => onRadioKey(e, tool.name, mode)}>
                      {MODES.map((m) => (
                        <button
                          key={m}
                          type="button"
                          role="radio"
                          aria-checked={mode === m}
                          tabIndex={mode === m ? 0 : -1}
                          onClick={() => setDraft((d) => ({ ...d, [tool.name]: m }))}
                          className={cn(BUTTON, 'h-8 min-w-16 justify-center border px-3', mode === m ? SELECTED[m] : UNSELECTED)}
                        >
                          {modeLabels[m]}
                        </button>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}

      <div className="rounded-2xl border border-amber-300/70 px-4 py-3 text-xs">
        <p className="font-semibold text-amber-300">{r.noteTitle}</p>
        <p className="mt-1 text-muted">{r.noteBody}</p>
      </div>
      <div aria-live="assertive">
        {error ? <p role="alert" className="rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">{error}</p> : null}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted" role="status">
          {notice ?? fill(fill(fill(r.counter, { allow: counts[0] ?? 0 }), { ask: counts[1] ?? 0 }), { deny: counts[2] ?? 0 })}
        </p>
        <button type="button" disabled={busy !== null || changed.length === 0} onClick={() => void save()} className={`${BUTTON} bg-accent text-page`}>
          {busy === 'save' ? r.saving : r.save}
        </button>
      </div>
      {confirming ? (
        <ConfirmDialog
          title={r.deleteTitle}
          message={fill(r.deleteMessage, { name: server.name })}
          confirmLabel={r.delete}
          cancelLabel={t.common.cancel}
          onConfirm={() => void remove()}
          onCancel={() => setConfirming(false)}
        />
      ) : null}
    </li>
  );
}

function ConnectForm({ onAdded }: { onAdded: (s: RemoteMcp) => void }) {
  const t = useT();
  const r = t.studio.settings.addPlugin.remote;
  const errorText = useRemoteError();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [showToken, setShowToken] = useState(false);
  const schema = useMemo(() => buildRemoteSchema(r), [r]);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<RemoteFormValues>({ resolver: zodResolver(schema), defaultValues: { name: '', url: '', authHeader: 'Authorization', token: '' } });

  const submit = handleSubmit(async (v) => {
    setSubmitError(null);
    const pluginId = slugify(v.name);
    if (!pluginId) return setSubmitError(r.nameRequired);
    try {
      onAdded(await addRemoteMcp({ pluginId, name: v.name.trim(), url: v.url.trim(), authHeader: v.authHeader.trim(), ...(v.token ? { token: v.token } : {}) }));
      reset();
    } catch (e) {
      setSubmitError(errorText(e));
    }
  });
  const err = (msg?: string) => (msg ? <p className="mt-1 text-[11px] text-danger">{msg}</p> : null);

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <h3 className="text-sm font-semibold text-ink">{r.formTitle}</h3>
      <div>
        <label htmlFor="rmcp-name" className={LABEL}>{r.nameLabel}</label>
        <input id="rmcp-name" autoComplete="off" {...register('name')} aria-invalid={errors.name ? true : undefined} className={FIELD} />
        {err(errors.name?.message) ?? <p className="mt-1 text-[11px] text-muted">{r.nameHint}</p>}
      </div>
      <div>
        <label htmlFor="rmcp-url" className={LABEL}>{r.urlLabel}</label>
        <input id="rmcp-url" autoComplete="off" placeholder="https://mcp.example.com/mcp" {...register('url')} aria-invalid={errors.url ? true : undefined} className={`${FIELD} font-mono`} />
        {err(errors.url?.message) ?? <p className="mt-1 text-[11px] text-muted">{r.urlHint}</p>}
      </div>
      <div>
        <label htmlFor="rmcp-header" className={LABEL}>{r.authLabel}</label>
        <input id="rmcp-header" autoComplete="off" {...register('authHeader')} aria-invalid={errors.authHeader ? true : undefined} className={`${FIELD} font-mono`} />
        {err(errors.authHeader?.message) ?? <p className="mt-1 text-[11px] text-muted">{r.authHint}</p>}
      </div>
      <div>
        <label htmlFor="rmcp-token" className={LABEL}>{r.tokenLabel}</label>
        <div className="relative">
          <input id="rmcp-token" type={showToken ? 'text' : 'password'} autoComplete="new-password" {...register('token')} className={`${FIELD} pr-20 font-mono`} />
          <button
            type="button"
            aria-label={showToken ? r.hideToken : r.showToken}
            aria-pressed={showToken}
            onClick={() => setShowToken((v) => !v)}
            className="absolute right-2 top-3 rounded px-2 py-1 text-[11px] font-semibold text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z" />{showToken ? null : <path d="M3 3l18 18" />}<circle cx="12" cy="12" r="3" /></svg>
          </button>
        </div>
        <p className="mt-1 text-[11px] text-muted">{r.tokenHint}</p>
      </div>
      <div className="rounded-2xl border border-amber-300/70 px-4 py-3 text-xs">
        <p className="font-semibold text-amber-300">{r.noOauthTitle}</p>
        <p className="mt-1 text-muted">{r.noOauthBody}</p>
      </div>
      <div aria-live="assertive">
        {submitError ? <p role="alert" className="rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">{submitError}</p> : null}
      </div>
      <div className="flex justify-end">
        <button type="submit" disabled={isSubmitting} className={`${BUTTON} bg-accent text-page`}>
          {isSubmitting ? r.connecting : r.connect}
        </button>
      </div>
    </form>
  );
}

export function RemoteMcpPanel({ onChanged }: { onChanged?: () => void }) {
  const t = useT();
  const r = t.studio.settings.addPlugin.remote;
  const [servers, setServers] = useState<RemoteMcp[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const reload = useCallback(async () => {
    try {
      setServers(await listRemoteMcp());
    } catch (e) {
      setLoadError(mapDomainErrorMessage(e, t, r.loadError));
    }
  }, [t, r.loadError]);
  useEffect(() => {
    void reload();
  }, [reload]);
  const changed = () => {
    void reload();
    onChanged?.();
  };

  return (
    <div className="mt-4 space-y-6">
      {loadError ? <p role="alert" className="text-xs text-danger">{loadError}</p> : null}
      {servers === null && !loadError ? <p className="text-xs text-muted">{r.loading}</p> : null}
      {servers && servers.length > 0 ? (
        <section aria-label={r.serversHeading}>
          <ul className="space-y-4">
            {servers.map((s) => (
              <ServerCard key={s.pluginId} server={s} onChanged={changed} onDeleted={changed} />
            ))}
          </ul>
        </section>
      ) : null}
      <ConnectForm onAdded={changed} />
    </div>
  );
}
