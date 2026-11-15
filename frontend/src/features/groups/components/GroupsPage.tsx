import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, FolderKey, Lock, Plus } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { SuiteShell } from '@/features/auth/components/SuiteShell';
import type { UserRead } from '@/features/auth/schemas';
import { useAuth } from '@/features/auth/useAuth';
import { listUsers } from '@/features/users/api';
import { SuiteApiError } from '@/lib/suite-http';
import {
  addGroupMember,
  createGroup,
  deleteGroup,
  getGroup,
  listGroups,
  removeGroupMember,
  updateGroup,
} from '../api';
import {
  type GroupCreateInput,
  groupCreateSchema,
  type GroupDetailRead,
  type GroupRead,
} from '../schemas';
import { GroupDetailPanel } from './GroupDetailPanel';

export function GroupsPage() {
  const { hasPermission } = useAuth();
  const canReadUsers = hasPermission('users:manage');

  const [groups, setGroups] = useState<GroupRead[]>([]);
  const [total, setTotal] = useState(0);
  const [availableUsers, setAvailableUsers] = useState<UserRead[]>([]);
  const [selectedGroup, setSelectedGroup] = useState<GroupDetailRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<GroupCreateInput>({
    resolver: zodResolver(groupCreateSchema),
    defaultValues: {
      name: '',
      description: '',
    },
  });

  const load = useCallback(async () => {
    setLoading(true);
    setPageError(null);
    try {
      const groupsRes = await listGroups(50, 0);
      setGroups(groupsRes.items);
      setTotal(groupsRes.total);
    } catch (error) {
      setPageError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare la lista dei gruppi.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!canReadUsers) {
      return;
    }
    void listUsers(100, 0)
      .then((res) => setAvailableUsers(res.items))
      .catch(() => {
        // User list is optional for member selection; manual UUID fallback remains available.
      });
  }, [canReadUsers]);

  const handleCreate = handleSubmit(async (values) => {
    setActionError(null);
    try {
      const parsed = groupCreateSchema.parse(values);
      const created = await createGroup(parsed);
      setGroups((prev) => [...prev, created]);
      setTotal((prev) => prev + 1);
      setSelectedGroup(created);
      reset({ name: '', description: '' });
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile creare il nuovo gruppo.',
      );
    }
  });

  const handleSelectGroup = async (groupId: string) => {
    setDetailError(null);
    setDetailBusy(true);
    try {
      const detail = await getGroup(groupId);
      setSelectedGroup(detail);
    } catch (error) {
      setActionError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile caricare i dettagli del gruppo.',
      );
    } finally {
      setDetailBusy(false);
    }
  };

  const handleUpdate = async (
    groupId: string,
    payload: { name?: string; description?: string | null },
  ) => {
    setDetailError(null);
    setDetailBusy(true);
    try {
      const updated = await updateGroup(groupId, payload);
      setSelectedGroup(updated);
      setGroups((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (error) {
      setDetailError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile aggiornare il gruppo.',
      );
    } finally {
      setDetailBusy(false);
    }
  };

  const handleDelete = async (groupId: string) => {
    setDetailError(null);
    setDetailBusy(true);
    try {
      await deleteGroup(groupId);
      setGroups((prev) => prev.filter((item) => item.id !== groupId));
      setTotal((prev) => Math.max(0, prev - 1));
      setSelectedGroup(null);
    } catch (error) {
      setDetailError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile eliminare il gruppo.',
      );
    } finally {
      setDetailBusy(false);
    }
  };

  const handleAddMember = async (groupId: string, userId: string) => {
    setDetailError(null);
    setDetailBusy(true);
    try {
      const updated = await addGroupMember(groupId, { userId });
      setSelectedGroup(updated);
      setGroups((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (error) {
      setDetailError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile aggiungere il membro.',
      );
    } finally {
      setDetailBusy(false);
    }
  };

  const handleRemoveMember = async (groupId: string, userId: string) => {
    setDetailError(null);
    setDetailBusy(true);
    try {
      await removeGroupMember(groupId, userId);
      const refreshed = await getGroup(groupId);
      setSelectedGroup(refreshed);
      setGroups((prev) =>
        prev.map((item) => (item.id === refreshed.id ? refreshed : item)),
      );
    } catch (error) {
      setDetailError(
        error instanceof SuiteApiError
          ? error.message
          : 'Impossibile rimuovere il membro.',
      );
    } finally {
      setDetailBusy(false);
    }
  };

  const systemGroups = groups.filter((g) => g.isSystem);
  const customGroups = groups.filter((g) => !g.isSystem);

  return (
    <SuiteShell>
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
              Gruppi Suite
            </h1>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Gestisci i gruppi di sistema e personalizzati per l&apos;accesso ai moduli.
            </p>
          </div>
          <span className="rounded-full border border-borderSubtle bg-surface px-3 py-1 font-mono text-xs tabular-nums text-[#94A3B8]">
            Totale: {total}
          </span>
        </header>

        <section
          aria-labelledby="create-group-title"
          className="rounded-2xl border border-borderSubtle bg-surface p-6"
        >
          <div className="mb-4 flex items-center gap-2">
            <Plus className="h-4 w-4 text-suiteBright" aria-hidden="true" />
            <h2 id="create-group-title" className="text-base font-semibold text-[#F8FAFC]">
              Crea gruppo personalizzato
            </h2>
          </div>

          <form
            onSubmit={(event) => void handleCreate(event)}
            noValidate
            className="grid gap-4 sm:grid-cols-2"
          >
            <div>
              <label
                htmlFor="create-group-name"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Nome gruppo
              </label>
              <input
                id="create-group-name"
                type="text"
                placeholder="es. research_team"
                aria-invalid={errors.name ? 'true' : 'false'}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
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
                htmlFor="create-group-description"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Descrizione (opzionale)
              </label>
              <input
                id="create-group-description"
                type="text"
                placeholder="Scopo del gruppo"
                aria-invalid={errors.description ? 'true' : 'false'}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
                {...register('description')}
              />
              {errors.description ? (
                <p role="alert" className="mt-1 text-xs text-danger">
                  {errors.description.message}
                </p>
              ) : null}
            </div>

            <div className="sm:col-span-2">
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex items-center gap-2 rounded-xl bg-suitePrimary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-suiteBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSubmitting ? 'Creazione…' : 'Crea gruppo'}
              </button>
            </div>
          </form>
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

        {selectedGroup ? (
          <GroupDetailPanel
            group={selectedGroup}
            availableUsers={availableUsers}
            canReadUsers={canReadUsers}
            busy={detailBusy}
            error={detailError}
            onUpdate={handleUpdate}
            onDelete={handleDelete}
            onAddMember={handleAddMember}
            onRemoveMember={handleRemoveMember}
            onClose={() => setSelectedGroup(null)}
          />
        ) : null}

        <section
          aria-labelledby="groups-list-title"
          className="rounded-2xl border border-borderSubtle bg-surface p-6"
        >
          <div className="mb-4 flex items-center gap-2">
            <FolderKey className="h-4 w-4 text-suiteBright" aria-hidden="true" />
            <h2 id="groups-list-title" className="text-base font-semibold text-[#F8FAFC]">
              Elenco gruppi
            </h2>
          </div>

          {loading ? (
            <p className="text-sm text-[#94A3B8]">Caricamento gruppi…</p>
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
          ) : groups.length === 0 ? (
            <p className="text-sm text-[#94A3B8]">Nessun gruppo configurato.</p>
          ) : (
            <div className="space-y-6">
              <div>
                <h3 className="mb-3 text-xs font-medium text-[#94A3B8]">
                  Gruppi di sistema ({systemGroups.length})
                </h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  {systemGroups.map((group) => (
                    <button
                      key={group.id}
                      type="button"
                      onClick={() => void handleSelectGroup(group.id)}
                      className={`flex flex-col justify-between rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright ${
                        selectedGroup?.id === group.id
                          ? 'border-suiteBright bg-elevated'
                          : 'border-borderSubtle bg-elevated/50 hover:border-borderHover'
                      }`}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <span className="font-mono text-sm font-medium text-[#F8FAFC]">
                          {group.name}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-2 py-0.5 text-[11px] font-medium text-suiteBright">
                          <Lock className="h-3 w-3" aria-hidden="true" />
                          Sistema
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-[#94A3B8]">
                        {group.description ?? 'Nessuna descrizione'}
                      </p>
                      <p className="mt-3 font-mono text-xs tabular-nums text-[#64748B]">
                        Membri: {group.memberCount}
                      </p>
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="mb-3 text-xs font-medium text-[#94A3B8]">
                  Gruppi personalizzati ({customGroups.length})
                </h3>
                {customGroups.length === 0 ? (
                  <p className="rounded-xl border border-borderSubtle bg-elevated/40 px-4 py-3 text-xs text-[#94A3B8]">
                    Nessun gruppo personalizzato creato.
                  </p>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {customGroups.map((group) => (
                      <button
                        key={group.id}
                        type="button"
                        onClick={() => void handleSelectGroup(group.id)}
                        className={`flex flex-col justify-between rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright ${
                          selectedGroup?.id === group.id
                            ? 'border-suiteBright bg-elevated'
                            : 'border-borderSubtle bg-elevated/50 hover:border-borderHover'
                        }`}
                      >
                        <div className="flex w-full items-center justify-between gap-2">
                          <span className="font-mono text-sm font-medium text-[#F8FAFC]">
                            {group.name}
                          </span>
                          <span className="rounded-full border border-borderSubtle bg-surface px-2 py-0.5 text-[11px] text-[#94A3B8]">
                            Personalizzato
                          </span>
                        </div>
                        <p className="mt-1.5 text-xs text-[#94A3B8]">
                          {group.description ?? 'Nessuna descrizione'}
                        </p>
                        <p className="mt-3 font-mono text-xs tabular-nums text-[#64748B]">
                          Membri: {group.memberCount}
                        </p>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </section>
      </main>
    </SuiteShell>
  );
}
