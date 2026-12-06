import { type FormEvent, useCallback, useEffect, useState } from 'react';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { deleteRemoteEngine, getRemoteEngine, saveRemoteEngine } from '../api';
import type { RemoteEngine } from '../schemas';

const INPUT =
  'quant-glass-inset w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const LABEL = 'mb-1.5 block text-[12.5px] font-medium text-muted';
const BUTTON =
  'inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const GHOST =
  'rounded-xl border border-border px-4 py-2 text-xs font-medium text-ink transition-colors hover:bg-white/5 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export function RemoteEngineCard() {
  const t = useT();
  const s = t.studio.remoteEngine;
  const query = useLabQuery(getRemoteEngine, t.errors.forbidden, s.loadError);
  const [engine, setEngine] = useState<RemoteEngine | null>(null);
  const [podId, setPodId] = useState('');
  const [port, setPort] = useState('8000');
  const [model, setModel] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const show = useCallback((next: RemoteEngine) => {
    setEngine(next);
    if (next.configured) {
      setPodId(next.podId ?? '');
      setPort(String(next.port ?? 8000));
      setModel(next.model ?? '');
    }
  }, []);

  useEffect(() => {
    if (query.data) show(query.data);
  }, [query.data, show]);

  const fail = (caught: unknown) => {
    const codes: Record<string, string> = {
      remote_engine_key_rejected: s.keyRejected,
      remote_engine_model_not_found: s.modelNotFound,
      remote_engine_unreachable: s.unreachable,
    };
    const known = caught instanceof ApiError ? codes[caught.code] : undefined;
    setError(known ?? mapDomainErrorMessage(caught, t, s.loadError));
  };

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const key = apiKey.trim();
      show(await saveRemoteEngine({ podId: podId.trim(), port: Number(port), model: model.trim(), ...(key ? { apiKey: key } : {}) }));
      setApiKey('');
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(false);
    }
  };

  const onRemove = async () => {
    setBusy(true);
    setError(null);
    try {
      await deleteRemoteEngine();
      setEngine({ configured: false, podId: null, port: null, model: null, baseUrl: null, hasApiKey: false });
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="remote-engine-title" className="quant-glass-panel space-y-4 rounded-[28px] p-5">
      <div className="space-y-1">
        <h2 id="remote-engine-title" className="text-sm font-semibold text-ink">
          {s.title}
        </h2>
        <p className="text-xs text-muted">{s.subtitle}</p>
      </div>

      {query.status === 'error' ? <p className="text-xs text-danger">{query.errorMessage}</p> : null}
      {engine ? (
        <p role="status" className="text-xs text-muted">
          {engine.configured ? (
            <>
              <span className="font-semibold text-accent">{s.connected}</span>{' '}
              <span className="font-mono text-ink">{engine.baseUrl}</span> · {engine.model}
            </>
          ) : (
            s.notConfigured
          )}
        </p>
      ) : null}

      <form onSubmit={(e) => void onSave(e)} className="grid gap-3 sm:grid-cols-[2fr_1fr_2fr_2fr]">
        <div>
          <label htmlFor="remote-engine-pod" className={LABEL}>
            {s.podId}
          </label>
          <input
            id="remote-engine-pod"
            required
            pattern="[a-z0-9]{1,64}"
            autoComplete="off"
            spellCheck={false}
            value={podId}
            onChange={(e) => setPodId(e.target.value)}
            className={`${INPUT} font-mono`}
          />
        </div>
        <div>
          <label htmlFor="remote-engine-port" className={LABEL}>
            {s.port}
          </label>
          <input
            id="remote-engine-port"
            type="number"
            required
            min={1}
            max={65535}
            value={port}
            onChange={(e) => setPort(e.target.value)}
            className={`${INPUT} font-mono`}
          />
        </div>
        <div>
          <label htmlFor="remote-engine-model" className={LABEL}>
            {s.model}
          </label>
          <input
            id="remote-engine-model"
            required
            maxLength={200}
            autoComplete="off"
            spellCheck={false}
            value={model}
            onChange={(e) => setModel(e.target.value)}
            className={`${INPUT} font-mono`}
          />
        </div>
        <div>
          <label htmlFor="remote-engine-key" className={LABEL}>
            {s.apiKey}
          </label>
          <input
            id="remote-engine-key"
            type="password"
            maxLength={500}
            autoComplete="off"
            spellCheck={false}
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            aria-describedby={engine?.hasApiKey ? 'remote-engine-key-hint' : undefined}
            className={`${INPUT} font-mono`}
          />
        </div>
        {engine?.hasApiKey ? (
          <p id="remote-engine-key-hint" className="text-[11px] text-faint sm:col-span-4">
            {s.apiKeySaved}
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="quant-glass-inset px-4 py-3 text-xs text-danger sm:col-span-4">
            {error}
          </p>
        ) : null}
        <div className="flex gap-2 sm:col-span-4">
          <button type="submit" disabled={busy} className={BUTTON}>
            {busy ? s.saving : s.save}
          </button>
          {engine?.configured ? (
            <button type="button" disabled={busy} onClick={() => void onRemove()} className={GHOST}>
              {s.remove}
            </button>
          ) : null}
        </div>
      </form>
    </section>
  );
}
