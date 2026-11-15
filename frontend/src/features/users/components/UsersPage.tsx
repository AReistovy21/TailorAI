import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Plus, Users } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import type { UserRead } from '@/features/auth/schemas';
import { useAuth } from '@/features/auth/useAuth';
import { InvitationsPanel } from '@/features/invitations/components/InvitationsPanel';
import { SuiteApiError } from '@/lib/suite-http';
import { createUser, listUsers, updateUser } from '../api';
import { type UserCreateInput, userCreateSchema } from '../schemas';

const ROLE_OPTIONS = [
  'admin',
  'software_engineer',
  'ai_engineer',
  'stakeholder',
] as const;

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<UserRead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);
  const [groupsText, setGroupsText] = useState('');

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<UserCreateInput>({
    resolver: zodResolver(userCreateSchema),
    defaultValues: {
      email: '',
      password: '',
      role: 'software_engineer',
      groups: [],
      isActive: true,
    },
  });

  const load = useCallback(async () => {
    setLoading(true);
    setPageError(null);
    try {
      const result = await listUsers(50, 0);
      setUsers(result.items);
      setTotal(result.total);
    } catch (error) {
      setPageError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare la lista utenti.',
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
    const parsedGroups = groupsText
      .split(',')
      .map((item) => item.trim())
      .filter((item) => item.length > 0);

    try {
      const created = await createUser({
        email: values.email,
        password: values.password,
        role: values.role,
        groups: parsedGroups,
        isActive: values.isActive ?? true,
      });
      setUsers((prev) => [created, ...prev]);
      setTotal((prev) => prev + 1);
      reset({
        email: '',
        password: '',
        role: 'software_engineer',
        groups: [],
        isActive: true,
      });
      setGroupsText('');
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile creare il nuovo utente.',
      );
    }
  });

  const handleToggleActive = async (target: UserRead) => {
    setActionError(null);
    setBusyUserId(target.id);
    try {
      const updated = await updateUser(target.id, { isActive: !target.isActive });
      setUsers((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : "Impossibile aggiornare lo stato dell'utente.",
      );
    } finally {
      setBusyUserId(null);
    }
  };

  const handleRoleChange = async (target: UserRead, role: string) => {
    if (role === target.role) {
      return;
    }
    setActionError(null);
    setBusyUserId(target.id);
    try {
      const updated = await updateUser(target.id, { role });
      setUsers((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile aggiornare il ruolo.',
      );
    } finally {
      setBusyUserId(null);
    }
  };

  return (
    <SuiteShell>
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
              Gestione utenti Suite
            </h1>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Crea account del team, assegna ruoli e gestisci lo stato di accesso.
            </p>
          </div>
          <div className="inline-flex items-center gap-2 rounded-full border border-borderSubtle bg-surface px-3 py-1 text-xs font-mono tabular-nums text-[#94A3B8]">
            <Users className="h-3.5 w-3.5 text-suiteBright" aria-hidden="true" />
            <span>Totale: {total}</span>
          </div>
        </header>

        {actionError !== null ? (
          <div
            role="alert"
            className="flex items-center gap-3 rounded-xl border border-statusDanger/40 bg-statusDanger/10 px-4 py-3 text-sm text-[#F8FAFC]"
          >
            <AlertCircle className="h-4 w-4 shrink-0 text-statusDanger" aria-hidden="true" />
            <p>{actionError}</p>
          </div>
        ) : null}

        <section className="rounded-2xl border border-borderSubtle bg-surface p-6">
          <h2 className="mb-4 text-sm font-semibold text-[#F8FAFC]">Nuovo utente</h2>
          <form
            onSubmit={(event) => void handleCreate(event)}
            noValidate
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
          >
            <div className="space-y-1">
              <label htmlFor="create-user-email" className="block text-xs font-medium text-[#94A3B8]">
                Email
              </label>
              <input
                id="create-user-email"
                type="email"
                {...register('email')}
                placeholder="utente@quantlab.io"
                className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
              />
              {errors.email ? (
                <p className="text-xs text-statusDanger">{errors.email.message}</p>
              ) : null}
            </div>

            <div className="space-y-1">
              <label htmlFor="create-user-password" className="block text-xs font-medium text-[#94A3B8]">
                Password iniziale
              </label>
              <input
                id="create-user-password"
                type="password"
                {...register('password')}
                placeholder="Almeno 8 caratteri"
                className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
              />
              {errors.password ? (
                <p className="text-xs text-statusDanger">{errors.password.message}</p>
              ) : null}
            </div>

            <div className="space-y-1">
              <label htmlFor="create-user-role" className="block text-xs font-medium text-[#94A3B8]">
                Ruolo
              </label>
              <select
                id="create-user-role"
                {...register('role')}
                className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] focus:border-suiteBright focus:outline-none"
              >
                {ROLE_OPTIONS.map((roleName) => (
                  <option key={roleName} value={roleName}>
                    {roleName}
                  </option>
                ))}
              </select>
              {errors.role ? (
                <p className="text-xs text-statusDanger">{errors.role.message}</p>
              ) : null}
            </div>

            <div className="space-y-1">
              <label htmlFor="create-user-groups" className="block text-xs font-medium text-[#94A3B8]">
                Gruppi (separati da virgola)
              </label>
              <input
                id="create-user-groups"
                type="text"
                value={groupsText}
                onChange={(event) => setGroupsText(event.target.value)}
                placeholder="llm_team, vision_team"
                className="w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus:border-suiteBright focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2 lg:col-span-4 flex justify-end">
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex items-center gap-2 rounded-lg bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright disabled:opacity-50"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                <span>{isSubmitting ? 'Creazione…' : 'Crea utente'}</span>
              </button>
            </div>
          </form>
        </section>

        <section className="rounded-2xl border border-borderSubtle bg-surface p-6">
          {loading ? (
            <p role="status" className="text-sm text-[#94A3B8]">
              Caricamento utenti…
            </p>
          ) : pageError !== null ? (
            <div className="space-y-3">
              <p className="text-sm text-statusDanger">{pageError}</p>
              <button
                type="button"
                onClick={() => void load()}
                className="rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC]"
              >
                Riprova
              </button>
            </div>
          ) : users.length === 0 ? (
            <p className="text-sm text-[#94A3B8]">Nessun utente presente.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-borderSubtle text-xs text-[#94A3B8]">
                    <th className="pb-3 pr-4 font-medium">Email</th>
                    <th className="pb-3 pr-4 font-medium">Ruolo</th>
                    <th className="pb-3 pr-4 font-medium">Gruppi</th>
                    <th className="pb-3 pr-4 font-medium">Stato</th>
                    <th className="pb-3 text-right font-medium">Azioni</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle">
                  {users.map((item) => {
                    const isSelf = item.id === currentUser?.id;
                    const isBusy = busyUserId === item.id;
                    return (
                      <tr key={item.id}>
                        <td className="py-3 pr-4 text-[#F8FAFC]">{item.email}</td>
                        <td className="py-3 pr-4">
                          <select
                            aria-label={`Ruolo per ${item.email}`}
                            value={item.role}
                            disabled={isSelf || isBusy}
                            onChange={(event) =>
                              void handleRoleChange(item, event.target.value)
                            }
                            className="rounded-lg border border-borderSubtle bg-elevated px-2.5 py-1 text-xs text-[#F8FAFC] disabled:opacity-50"
                          >
                            {ROLE_OPTIONS.map((roleName) => (
                              <option key={roleName} value={roleName}>
                                {roleName}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="py-3 pr-4 text-xs text-[#94A3B8]">
                          {item.groups.length > 0 ? item.groups.join(', ') : 'Nessuno'}
                        </td>
                        <td className="py-3 pr-4">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                              item.isActive
                                ? 'bg-statusSuccess/15 text-statusSuccess'
                                : 'bg-statusDanger/15 text-statusDanger'
                            }`}
                          >
                            {item.isActive ? 'Attivo' : 'Disattivato'}
                          </span>
                        </td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleToggleActive(item)}
                            className="rounded-lg border border-borderSubtle bg-elevated px-3 py-1 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover disabled:opacity-50"
                          >
                            {item.isActive ? 'Disattiva' : 'Attiva'}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <InvitationsPanel />
      </main>
    </SuiteShell>
  );
}
