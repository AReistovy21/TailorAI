import { Check, Copy, MailPlus, XCircle } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { SuiteApiError } from '@/lib/suite-http';
import { inviteUser, listInvitations, revokeInvitation } from '../api';
import type { InvitationCreated, InvitationRead } from '../schemas';

const ROLE_OPTIONS = [
  'admin',
  'software_engineer',
  'ai_engineer',
  'stakeholder',
] as const;

const STATUS_LABELS: Record<InvitationRead['status'], string> = {
  pending: 'In attesa',
  accepted: 'Accettato',
  revoked: 'Revocato',
  expired: 'Scaduto',
};

export function InvitationsPanel() {
  const [invitations, setInvitations] = useState<InvitationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<string>('software_engineer');
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastCreated, setLastCreated] = useState<InvitationCreated | null>(null);
  const [copied, setCopied] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await listInvitations();
      setInvitations(result.items);
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare gli inviti.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleInvite = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setCopied(false);
    setSubmitting(true);
    try {
      const created = await inviteUser({
        email: email.trim(),
        role,
        groups: [],
      });
      setLastCreated(created);
      setInvitations((prev) => [created, ...prev]);
      setEmail('');
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : "Impossibile inviare l'invito.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async () => {
    if (!lastCreated) {
      return;
    }
    await navigator.clipboard.writeText(lastCreated.inviteUrl);
    setCopied(true);
  };

  const handleRevoke = async (invitationId: string) => {
    setErrorMessage(null);
    setRevokingId(invitationId);
    try {
      const updated = await revokeInvitation(invitationId);
      setInvitations((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch (error) {
      setErrorMessage(
        error instanceof SuiteApiError
          ? error.message
          : "Impossibile revocare l'invito.",
      );
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <section className="space-y-4 rounded-2xl border border-borderSubtle bg-surface p-6">
      <div>
        <h2 className="text-sm font-semibold text-[#F8FAFC]">Inviti Team</h2>
        <p className="mt-1 text-xs text-[#94A3B8]">
          Genera un invito monouso con scadenza (72h). In ambienti senza email puoi
          copiare il link manualmente.
        </p>
      </div>

      {errorMessage !== null ? (
        <p role="alert" className="text-sm text-statusDanger">
          {errorMessage}
        </p>
      ) : null}

      <form onSubmit={(e) => void handleInvite(e)} className="flex flex-wrap items-end gap-3">
        <div className="min-w-[220px] flex-1 space-y-1">
          <label htmlFor="invite-email" className="block text-xs font-medium text-[#94A3B8]">
            Email collega
          </label>
          <input
            id="invite-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="collega@quantlab.io"
            className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
          />
        </div>
        <div className="w-48 space-y-1">
          <label htmlFor="invite-role" className="block text-xs font-medium text-[#94A3B8]">
            Ruolo
          </label>
          <select
            id="invite-role"
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] focus:border-suiteBright focus:outline-none"
          >
            {ROLE_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-2 rounded-lg bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright disabled:opacity-50"
        >
          <MailPlus className="h-4 w-4" aria-hidden="true" />
          <span>{submitting ? 'Invio…' : 'Invia invito'}</span>
        </button>
      </form>

      {lastCreated !== null ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-suitePrimary/40 bg-suitePrimary/10 px-4 py-3 text-xs">
          <div className="min-w-0 space-y-0.5">
            <p className="font-medium text-[#F8FAFC]">
              Invito pronto per {lastCreated.email}
            </p>
            <p className="truncate font-mono text-[#94A3B8]">{lastCreated.inviteUrl}</p>
          </div>
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-borderHover"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-statusSuccess" aria-hidden="true" />
                <span>Link copiato</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Copia link di invito</span>
              </>
            )}
          </button>
        </div>
      ) : null}

      {loading ? (
        <p className="text-xs text-[#94A3B8]">Caricamento inviti…</p>
      ) : invitations.length === 0 ? (
        <p className="text-xs text-[#94A3B8]">Nessun invito registrato.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-borderSubtle text-[#94A3B8]">
                <th className="pb-2 pr-4 font-medium">Email</th>
                <th className="pb-2 pr-4 font-medium">Ruolo</th>
                <th className="pb-2 pr-4 font-medium">Stato</th>
                <th className="pb-2 text-right font-medium">Azioni</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle">
              {invitations.map((inv) => (
                <tr key={inv.id}>
                  <td className="py-2.5 pr-4 text-[#F8FAFC]">{inv.email}</td>
                  <td className="py-2.5 pr-4 font-mono text-[#94A3B8]">{inv.role}</td>
                  <td className="py-2.5 pr-4">
                    <span className="inline-flex rounded-full border border-borderSubtle bg-elevated px-2 py-0.5 text-[11px] text-[#F8FAFC]">
                      {STATUS_LABELS[inv.status]}
                    </span>
                  </td>
                  <td className="py-2.5 text-right">
                    {inv.status === 'pending' ? (
                      <button
                        type="button"
                        disabled={revokingId === inv.id}
                        onClick={() => void handleRevoke(inv.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-borderSubtle bg-elevated px-2.5 py-1 text-[11px] font-medium text-[#F8FAFC] hover:border-statusDanger/60 disabled:opacity-50"
                      >
                        <XCircle className="h-3 w-3 text-statusDanger" aria-hidden="true" />
                        <span>Revoca</span>
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
