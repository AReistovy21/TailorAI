import { AlertCircle, Lock, ShieldCheck, WifiOff } from 'lucide-react';
import { type FormEvent, useCallback, useEffect, useState } from 'react';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import { SuiteApiError } from '@/lib/suite-http';
import {
  disableTotp,
  getSecurityPolicy,
  getTotpStatus,
  setupTotp,
  verifyTotp,
} from '../api';
import {
  type SecurityPolicy,
  totpCodeSchema,
  type TotpSetup,
  type TotpStatus,
} from '../schemas';

export function SecurityPage() {
  const [status, setStatus] = useState<TotpStatus | null>(null);
  const [policy, setPolicy] = useState<SecurityPolicy | null>(null);
  const [setupData, setSetupData] = useState<TotpSetup | null>(null);
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const [totpRes, policyRes] = await Promise.all([
        getTotpStatus(),
        getSecurityPolicy(),
      ]);
      setStatus(totpRes);
      setPolicy(policyRes);
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare le impostazioni di sicurezza.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleStartSetup = async () => {
    setErrorMessage(null);
    setNotice(null);
    setBusy(true);
    try {
      const data = await setupTotp();
      setSetupData(data);
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile avviare la configurazione 2FA.',
      );
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async (event: FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setNotice(null);
    const parsed = totpCodeSchema.safeParse({ code });
    if (!parsed.success) {
      setErrorMessage(parsed.error.issues[0]?.message ?? 'Codice TOTP non valido.');
      return;
    }
    setBusy(true);
    try {
      const updated = await verifyTotp(parsed.data.code);
      setStatus(updated);
      setSetupData(null);
      setCode('');
      setNotice('Autenticazione a due fattori (2FA TOTP) attivata.');
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Codice TOTP non valido.',
      );
    } finally {
      setBusy(false);
    }
  };

  const handleDisable = async (event: FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setNotice(null);
    const parsed = totpCodeSchema.safeParse({ code });
    if (!parsed.success) {
      setErrorMessage(parsed.error.issues[0]?.message ?? 'Codice TOTP non valido.');
      return;
    }
    setBusy(true);
    try {
      const updated = await disableTotp(parsed.data.code);
      setStatus(updated);
      setCode('');
      setNotice('Autenticazione a due fattori (2FA TOTP) disattivata.');
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile disattivare il 2FA.',
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <SuiteShell>
      <main className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Sicurezza e 2FA
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Configura l&apos;autenticazione a due fattori (TOTP) e verifica le policy di accesso della Suite.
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

        {notice ? (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-suitePrimary/40 bg-suitePrimary/10 px-4 py-3 text-sm text-suiteBright"
          >
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{notice}</span>
          </div>
        ) : null}

        {loading ? (
          <p className="text-sm text-[#94A3B8]">Caricamento impostazioni di sicurezza…</p>
        ) : (
          <>
            <section
              aria-labelledby="policy-title"
              className="rounded-2xl border border-borderSubtle bg-surface p-6"
            >
              <div className="mb-3 flex items-center gap-2">
                {policy?.airGapped ? (
                  <WifiOff className="h-4 w-4 text-suiteBright" aria-hidden="true" />
                ) : (
                  <Lock className="h-4 w-4 text-suiteBright" aria-hidden="true" />
                )}
                <h2 id="policy-title" className="text-base font-semibold text-[#F8FAFC]">
                  Policy ambiente
                </h2>
              </div>
              <dl className="grid gap-3 text-xs sm:grid-cols-2">
                <div className="rounded-xl border border-borderSubtle bg-elevated/50 p-3">
                  <dt className="text-[#94A3B8]">Modalità Air-Gapped</dt>
                  <dd className="mt-1 font-mono text-sm text-[#F8FAFC]">
                    {policy?.airGapped ? 'Attiva (OAuth/SSO/2FA esterni disabilitati)' : 'Disattiva'}
                  </dd>
                </div>
                <div className="rounded-xl border border-borderSubtle bg-elevated/50 p-3">
                  <dt className="text-[#94A3B8]">2FA obbligatorio per Admin</dt>
                  <dd className="mt-1 font-mono text-sm text-[#F8FAFC]">
                    {policy?.requireAdmin2fa && !policy?.airGapped ? 'Obbligatorio' : 'Opzionale'}
                  </dd>
                </div>
                <div className="rounded-xl border border-borderSubtle bg-elevated/50 p-3">
                  <dt className="text-[#94A3B8]">GitHub OAuth</dt>
                  <dd className="mt-1 font-mono text-sm text-[#F8FAFC]">
                    {policy?.githubOauthEnabled ? 'Abilitato' : 'Non configurato'}
                  </dd>
                </div>
                <div className="rounded-xl border border-borderSubtle bg-elevated/50 p-3">
                  <dt className="text-[#94A3B8]">SSO Aziendale (SAML/OIDC)</dt>
                  <dd className="mt-1 font-mono text-sm text-[#F8FAFC]">
                    {policy?.ssoEnabled ? 'Abilitato' : 'Non configurato'}
                  </dd>
                </div>
              </dl>
            </section>

            <section
              aria-labelledby="totp-title"
              className="rounded-2xl border border-borderSubtle bg-surface p-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 id="totp-title" className="text-base font-semibold text-[#F8FAFC]">
                    Autenticazione a due fattori (2FA TOTP)
                  </h2>
                  <p className="mt-1 text-xs text-[#94A3B8]">
                    Stato attuale:{' '}
                    <span className="font-mono text-[#F8FAFC]">
                      {status?.enabled ? 'Attivo' : 'Non attivo'}
                    </span>
                    {status?.required ? ' (richiesto per il ruolo admin)' : ''}
                  </p>
                </div>

                {!status?.enabled && !status?.airGapped && !setupData ? (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleStartSetup()}
                    className="rounded-xl bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright disabled:opacity-50"
                  >
                    Configura 2FA
                  </button>
                ) : null}
              </div>

              {setupData ? (
                <form onSubmit={(e) => void handleVerify(e)} className="mt-5 space-y-4">
                  <div className="rounded-xl border border-borderSubtle bg-elevated p-4 text-xs">
                    <p className="font-medium text-[#F8FAFC]">
                      Inserisci questa chiave nella tua app Authenticator:
                    </p>
                    <p className="mt-2 font-mono text-sm text-suiteBright">
                      {setupData.secret}
                    </p>
                    <p className="mt-2 break-all font-mono text-[11px] text-[#64748B]">
                      {setupData.otpauthUri}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-end gap-3">
                    <div>
                      <label
                        htmlFor="totp-verify-code"
                        className="block text-xs font-medium text-[#94A3B8]"
                      >
                        Codice a 6 cifre
                      </label>
                      <input
                        id="totp-verify-code"
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        value={code}
                        onChange={(e) => setCode(e.target.value)}
                        placeholder="123456"
                        className="mt-1.5 w-40 rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded-xl bg-suitePrimary px-4 py-2 text-sm font-medium text-white hover:bg-suiteBright disabled:opacity-50"
                    >
                      Verifica e attiva
                    </button>
                  </div>
                </form>
              ) : null}

              {status?.enabled && !status.required ? (
                <form onSubmit={(e) => void handleDisable(e)} className="mt-5 flex flex-wrap items-end gap-3">
                  <div>
                    <label
                      htmlFor="totp-disable-code"
                      className="block text-xs font-medium text-[#94A3B8]"
                    >
                      Codice TOTP per disattivare
                    </label>
                    <input
                      id="totp-disable-code"
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                      placeholder="123456"
                      className="mt-1.5 w-40 rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC]"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-2 text-xs font-medium text-danger hover:bg-danger/20 disabled:opacity-50"
                  >
                    Disattiva 2FA
                  </button>
                </form>
              ) : null}
            </section>
          </>
        )}
      </main>
    </SuiteShell>
  );
}
