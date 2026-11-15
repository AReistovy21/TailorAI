import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, KeyRound, ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { SuiteApiError } from '@/lib/suite-http';
import { acceptInvitation, verifyInvitation } from '../api';
import {
  type InvitationAcceptForm,
  invitationAcceptSchema,
  type InvitationVerify,
} from '../schemas';

export function AcceptInvitePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get('token')?.trim() ?? '';

  const [invite, setInvite] = useState<InvitationVerify | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<InvitationAcceptForm>({
    resolver: zodResolver(invitationAcceptSchema),
    defaultValues: { password: '', confirmPassword: '' },
  });

  useEffect(() => {
    let active = true;
    const run = async () => {
      if (!token) {
        setVerifyError('Link di invito mancante o non valido.');
        setLoading(false);
        return;
      }
      setLoading(true);
      setVerifyError(null);
      try {
        const info = await verifyInvitation(token);
        if (active) {
          setInvite(info);
        }
      } catch (error) {
        if (!active) {
          return;
        }
        if (error instanceof SuiteApiError && error.status === 410) {
          setVerifyError('Questo invito è scaduto. Chiedi un nuovo link all’amministratore.');
        } else {
          setVerifyError('Invito non valido, già utilizzato o revocato.');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    void run();
    return () => {
      active = false;
    };
  }, [token]);

  const onSubmit = handleSubmit(async (values) => {
    setSubmitError(null);
    try {
      await acceptInvitation(token, values.password);
      navigate('/login', {
        replace: true,
        state: { notice: 'Account attivato! Ora puoi accedere con la tua password.' },
      });
    } catch (error) {
      if (error instanceof SuiteApiError && error.status === 410) {
        setSubmitError('Questo invito è scaduto.');
      } else if (error instanceof SuiteApiError) {
        setSubmitError('Invito non valido o già utilizzato.');
      } else {
        setSubmitError('Errore imprevisto durante l’attivazione.');
      }
    }
  });

  return (
    <main className="flex min-h-[85vh] items-center justify-center px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-borderSubtle bg-surface p-6 sm:p-8">
        <header className="mb-6 space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-3 py-1 text-xs font-medium text-suiteBright">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Onboarding TailorAI Suite</span>
          </div>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Attiva il tuo account
          </h1>
        </header>

        {loading ? (
          <p role="status" className="text-sm text-[#94A3B8]">
            Verifica invito in corso…
          </p>
        ) : verifyError !== null ? (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-xl border border-statusDanger/40 bg-statusDanger/10 px-4 py-3 text-sm text-[#F8FAFC]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-statusDanger" aria-hidden="true" />
            <p>{verifyError}</p>
          </div>
        ) : (
          <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
            <div className="rounded-xl border border-borderSubtle bg-elevated px-4 py-3 text-xs text-[#94A3B8]">
              <p>
                Email: <span className="font-medium text-[#F8FAFC]">{invite?.email}</span>
              </p>
              <p className="mt-1">
                Ruolo assegnato: <span className="font-mono text-suiteBright">{invite?.role}</span>
              </p>
            </div>

            {submitError !== null ? (
              <div
                role="alert"
                className="flex items-start gap-3 rounded-xl border border-statusDanger/40 bg-statusDanger/10 px-4 py-3 text-sm text-[#F8FAFC]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-statusDanger" aria-hidden="true" />
                <p>{submitError}</p>
              </div>
            ) : null}

            <div className="space-y-1.5">
              <label htmlFor="invite-password" className="block text-sm font-medium text-[#F8FAFC]">
                Nuova password
              </label>
              <div className="relative">
                <KeyRound
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                  aria-hidden="true"
                />
                <input
                  id="invite-password"
                  type="password"
                  autoComplete="new-password"
                  {...register('password')}
                  placeholder="Almeno 8 caratteri"
                  className="w-full rounded-lg border border-borderSubtle bg-elevated py-2.5 pl-10 pr-3 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
                />
              </div>
              {errors.password ? (
                <p className="text-xs text-statusDanger">{errors.password.message}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="invite-confirm-password"
                className="block text-sm font-medium text-[#F8FAFC]"
              >
                Conferma password
              </label>
              <input
                id="invite-confirm-password"
                type="password"
                autoComplete="new-password"
                {...register('confirmPassword')}
                placeholder="Ripeti la password"
                className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
              />
              {errors.confirmPassword ? (
                <p className="text-xs text-statusDanger">{errors.confirmPassword.message}</p>
              ) : null}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex w-full items-center justify-center rounded-lg bg-suitePrimary px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-suiteBright disabled:opacity-50"
            >
              {isSubmitting ? 'Attivazione…' : 'Attiva account'}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
