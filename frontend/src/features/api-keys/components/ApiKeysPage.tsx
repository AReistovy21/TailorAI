import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Check, Copy, KeyRound, Plus, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import { SuiteApiError } from '@/lib/suite-http';
import { createApiKey, listApiKeys, revokeApiKey } from '../api';
import {
  type ApiKeyCreateInput,
  apiKeyCreateSchema,
  type ApiKeyRead,
} from '../schemas';

export function ApiKeysPage() {
  const [keys, setKeys] = useState<ApiKeyRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ApiKeyCreateInput>({
    resolver: zodResolver(apiKeyCreateSchema),
    defaultValues: { name: '', expiresInDays: '' },
  });

  const load = useCallback(async () => {
    setLoading(true);
    setPageError(null);
    try {
      const res = await listApiKeys(50, 0);
      setKeys(res.items);
      setTotal(res.total);
    } catch (error) {
      setPageError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare le API key.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = handleSubmit(async (values) => {
    setActionError(null);
    setCreatedSecret(null);
    setCopied(false);
    try {
      const parsed = apiKeyCreateSchema.parse(values);
      const created = await createApiKey(parsed);
      setCreatedSecret(created.rawKey);
      setKeys((prev) => [created, ...prev]);
      setTotal((prev) => prev + 1);
      reset({ name: '', expiresInDays: '' });
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile creare la nuova API key.',
      );
    }
  });

  const handleRevoke = async (keyId: string) => {
    setActionError(null);
    setBusyId(keyId);
    try {
      await revokeApiKey(keyId);
      setKeys((prev) =>
        prev.map((item) =>
          item.id === keyId ? { ...item, revokedAt: new Date().toISOString() } : item,
        ),
      );
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile revocare la API key.',
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleCopySecret = async () => {
    if (!createdSecret) {
      return;
    }
    await navigator.clipboard.writeText(createdSecret);
    setCopied(true);
  };

  return (
    <SuiteShell>
      <main className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
              API Key
            </h1>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Genera e revoca chiavi per client automatici con header Authorization Bearer o X-API-Key.
            </p>
          </div>
          <span className="rounded-full border border-borderSubtle bg-surface px-3 py-1 font-mono text-xs tabular-nums text-[#94A3B8]">
            Totale: {total}
          </span>
        </header>

        <section
          aria-labelledby="create-apikey-title"
          className="rounded-2xl border border-borderSubtle bg-surface p-6"
        >
          <div className="mb-4 flex items-center gap-2">
            <Plus className="h-4 w-4 text-suiteBright" aria-hidden="true" />
            <h2 id="create-apikey-title" className="text-base font-semibold text-[#F8FAFC]">
              Nuova API Key
            </h2>
          </div>

          <form
            onSubmit={(event) => void handleCreate(event)}
            noValidate
            className="grid gap-4 sm:grid-cols-2"
          >
            <div>
              <label
                htmlFor="apikey-name"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Nome chiave
              </label>
              <input
                id="apikey-name"
                type="text"
                placeholder="es. CI Pipeline"
                aria-invalid={errors.name ? 'true' : 'false'}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
                {...register('name')}
              />
              {errors.name ? (
                <p role="alert" className="mt-1 text-xs text-danger">
                  {errors.name.message}
                </p>
              ) : null}
            </div>

            <div>
              <label
                htmlFor="apikey-expires"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Scadenza in giorni (opzionale)
              </label>
              <input
                id="apikey-expires"
                type="number"
                min={1}
                max={3650}
                placeholder="Nessuna scadenza"
                aria-invalid={errors.expiresInDays ? 'true' : 'false'}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
                {...register('expiresInDays')}
              />
              {errors.expiresInDays ? (
                <p role="alert" className="mt-1 text-xs text-danger">
                  {errors.expiresInDays.message}
                </p>
              ) : null}
            </div>

            <div className="sm:col-span-2">
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex items-center gap-2 rounded-xl bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSubmitting ? 'Generazione…' : 'Genera API Key'}
              </button>
            </div>
          </form>

          {createdSecret ? (
            <div
              role="status"
              className="mt-4 rounded-xl border border-suitePrimary/40 bg-suitePrimary/10 p-4"
            >
              <p className="text-xs font-medium text-suiteBright">
                Copia ora la tua API key: non verrà più mostrata.
              </p>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                <code className="break-all font-mono text-xs text-[#F8FAFC]">
                  {createdSecret}
                </code>
                <button
                  type="button"
                  onClick={() => void handleCopySecret()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-borderHover"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-suiteBright" aria-hidden="true" />
                      <span>Copiata</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Copia</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          ) : null}
        </section>

        {actionError ? (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{actionError}</span>
          </div>
        ) : null}

        <section
          aria-labelledby="apikeys-list-title"
          className="rounded-2xl border border-borderSubtle bg-surface p-6"
        >
          <div className="mb-4 flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-suiteBright" aria-hidden="true" />
            <h2 id="apikeys-list-title" className="text-base font-semibold text-[#F8FAFC]">
              Chiavi attive e revocate
            </h2>
          </div>

          {loading ? (
            <p className="text-sm text-[#94A3B8]">Caricamento API key…</p>
          ) : pageError ? (
            <div role="alert" className="space-y-3 text-sm text-danger">
              <p>{pageError}</p>
              <button
                type="button"
                onClick={() => void load()}
                className="rounded-xl border border-borderSubtle bg-elevated px-3.5 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-borderHover"
              >
                Riprova
              </button>
            </div>
          ) : keys.length === 0 ? (
            <p className="text-sm text-[#94A3B8]">Nessuna API key generata.</p>
          ) : (
            <ul className="divide-y divide-borderSubtle rounded-xl border border-borderSubtle bg-elevated/40">
              {keys.map((item) => (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-[#F8FAFC]">{item.name}</span>
                      <span className="rounded-full bg-surface px-2 py-0.5 font-mono text-xs text-[#94A3B8]">
                        {item.keyPrefix}…
                      </span>
                      {item.revokedAt ? (
                        <span className="rounded-full border border-danger/30 bg-danger/10 px-2 py-0.5 text-[11px] text-danger">
                          Revocata
                        </span>
                      ) : (
                        <span className="rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-2 py-0.5 text-[11px] text-suiteBright">
                          Attiva
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#64748B]">
                      {item.expiresAt
                        ? `Scadenza: ${new Date(item.expiresAt).toLocaleDateString('it-IT')}`
                        : 'Senza scadenza'}
                    </p>
                  </div>

                  {!item.revokedAt ? (
                    <button
                      type="button"
                      disabled={busyId === item.id}
                      onClick={() => void handleRevoke(item.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-danger/40 bg-danger/10 px-3 py-1.5 text-xs font-medium text-danger transition-colors hover:bg-danger/20 disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Revoca</span>
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </SuiteShell>
  );
}
