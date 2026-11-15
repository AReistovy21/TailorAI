import { AlertCircle, Download, ShieldAlert, ShieldCheck, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import { useAuth } from '@/features/auth/useAuth';
import { SuiteApiError } from '@/lib/suite-http';
import {
  deleteMyAccount,
  exportMyData,
  listAuthLogs,
  purgeAuthLogs,
} from '../api';
import type { AuthLogRead, DataExportRead } from '../schemas';

export function PrivacyPage() {
  const { hasPermission } = useAuth();
  const canManageLogs = hasPermission('users:manage');
  const navigate = useNavigate();

  const [exportData, setExportData] = useState<DataExportRead | null>(null);
  const [exporting, setExporting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [logs, setLogs] = useState<AuthLogRead[]>([]);
  const [logsTotal, setLogsTotal] = useState(0);
  const [retentionDays, setRetentionDays] = useState(90);
  const [logsLoading, setLogsLoading] = useState(false);
  const [purging, setPurging] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    if (!canManageLogs) {
      return;
    }
    setLogsLoading(true);
    try {
      const res = await listAuthLogs(25, 0);
      setLogs(res.items);
      setLogsTotal(res.total);
      setRetentionDays(res.retentionDays);
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare i log di autenticazione.',
      );
    } finally {
      setLogsLoading(false);
    }
  }, [canManageLogs]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  const handleExport = async () => {
    setErrorMessage(null);
    setStatusMessage(null);
    setExporting(true);
    try {
      const data = await exportMyData();
      setExportData(data);
      setStatusMessage('Esportazione completata.');
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : "Impossibile esportare i dati dell'account.",
      );
    } finally {
      setExporting(false);
    }
  };

  const handleDeleteAccount = async () => {
    setErrorMessage(null);
    setDeleting(true);
    try {
      await deleteMyAccount();
      navigate('/login', { replace: true });
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : "Impossibile eliminare l'account.",
      );
      setDeleting(false);
    }
  };

  const handlePurge = async () => {
    setErrorMessage(null);
    setStatusMessage(null);
    setPurging(true);
    try {
      const res = await purgeAuthLogs(retentionDays);
      setStatusMessage(
        `Pulizia completata: ${res.deletedCount} log scaduti eliminati (conservazione ${res.retentionDays} giorni).`,
      );
      await loadLogs();
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile eseguire la pulizia dei log.',
      );
    } finally {
      setPurging(false);
    }
  };

  return (
    <SuiteShell>
      <main className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Privacy e Audit
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Esporta o elimina i tuoi dati personali (GDPR) e gestisci la conservazione dei log di autenticazione.
          </p>
        </header>

        {errorMessage ? (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        ) : null}

        {statusMessage ? (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-suitePrimary/40 bg-suitePrimary/10 px-4 py-3 text-sm text-suiteBright"
          >
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{statusMessage}</span>
          </div>
        ) : null}

        <section
          aria-labelledby="gdpr-export-title"
          className="rounded-2xl border border-borderSubtle bg-surface p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 id="gdpr-export-title" className="text-base font-semibold text-[#F8FAFC]">
                Accesso ed esportazione dati
              </h2>
              <p className="mt-1 text-xs text-[#94A3B8]">
                Visualizza ed esporta in JSON i dati del tuo account, le tue API key e i tuoi log di accesso.
              </p>
            </div>
            <button
              type="button"
              disabled={exporting}
              onClick={() => void handleExport()}
              className="inline-flex items-center gap-2 rounded-xl bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright disabled:opacity-50"
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>{exporting ? 'Esportazione…' : 'Esporta i miei dati'}</span>
            </button>
          </div>

          {exportData ? (
            <pre className="mt-4 max-h-64 overflow-auto rounded-xl border border-borderSubtle bg-elevated p-4 font-mono text-xs text-[#F8FAFC]">
              {JSON.stringify(exportData, null, 2)}
            </pre>
          ) : null}
        </section>

        <section
          aria-labelledby="gdpr-delete-title"
          className="rounded-2xl border border-danger/30 bg-surface p-6"
        >
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-danger" aria-hidden="true" />
            <h2 id="gdpr-delete-title" className="text-base font-semibold text-[#F8FAFC]">
              Cancellazione account
            </h2>
          </div>
          <p className="mt-1 text-xs text-[#94A3B8]">
            L&apos;operazione elimina definitivamente il tuo account Suite e revoca tutte le sessioni attive.
          </p>

          {!confirmDelete ? (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-danger/40 bg-danger/10 px-4 py-2 text-xs font-medium text-danger hover:bg-danger/20"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Elimina il mio account</span>
            </button>
          ) : (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={deleting}
                onClick={() => void handleDeleteAccount()}
                className="rounded-xl bg-danger px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
              >
                {deleting ? 'Eliminazione…' : 'Conferma eliminazione definitiva'}
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={() => setConfirmDelete(false)}
                className="rounded-xl border border-borderSubtle bg-elevated px-4 py-2 text-xs font-medium text-[#F8FAFC]"
              >
                Annulla
              </button>
            </div>
          )}
        </section>

        {canManageLogs ? (
          <section
            aria-labelledby="auth-logs-title"
            className="rounded-2xl border border-borderSubtle bg-surface p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 id="auth-logs-title" className="text-base font-semibold text-[#F8FAFC]">
                  Log di autenticazione ({logsTotal})
                </h2>
                <p className="mt-1 text-xs text-[#94A3B8]">
                  Conservazione predefinita: {retentionDays} giorni.
                </p>
              </div>
              <button
                type="button"
                disabled={purging}
                onClick={() => void handlePurge()}
                className="rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] hover:border-borderHover disabled:opacity-50"
              >
                {purging ? 'Pulizia…' : 'Esegui pulizia log scaduti'}
              </button>
            </div>

            {logsLoading ? (
              <p className="mt-4 text-xs text-[#94A3B8]">Caricamento log…</p>
            ) : logs.length === 0 ? (
              <p className="mt-4 text-xs text-[#94A3B8]">Nessun evento registrato.</p>
            ) : (
              <ul className="mt-4 divide-y divide-borderSubtle rounded-xl border border-borderSubtle bg-elevated/40">
                {logs.map((entry) => (
                  <li
                    key={entry.id}
                    className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-suiteBright">{entry.event}</span>
                      <span className="text-[#F8FAFC]">{entry.email}</span>
                      <span className="font-mono text-[#64748B]">{entry.ipAddress}</span>
                    </div>
                    <span className="font-mono tabular-nums text-[#64748B]">
                      {new Date(entry.createdAt).toLocaleString('it-IT')}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ) : null}
      </main>
    </SuiteShell>
  );
}
