import { AlertCircle, Lock, Trash2, UserPlus, Users, X } from 'lucide-react';
import { type FormEvent, useEffect, useState } from 'react';
import type { UserRead } from '@/features/auth/schemas';
import type { GroupDetailRead } from '../schemas';

export interface GroupDetailPanelProps {
  group: GroupDetailRead;
  availableUsers: UserRead[];
  canReadUsers: boolean;
  busy: boolean;
  error: string | null;
  onUpdate: (groupId: string, payload: { name?: string; description?: string | null }) => Promise<void>;
  onDelete: (groupId: string) => Promise<void>;
  onAddMember: (groupId: string, userId: string) => Promise<void>;
  onRemoveMember: (groupId: string, userId: string) => Promise<void>;
  onClose: () => void;
}

export function GroupDetailPanel({
  group,
  availableUsers,
  canReadUsers,
  busy,
  error,
  onUpdate,
  onDelete,
  onAddMember,
  onRemoveMember,
  onClose,
}: GroupDetailPanelProps) {
  const [name, setName] = useState(group.name);
  const [description, setDescription] = useState(group.description ?? '');
  const [selectedUserId, setSelectedUserId] = useState('');
  const [manualUserId, setManualUserId] = useState('');

  useEffect(() => {
    setName(group.name);
    setDescription(group.description ?? '');
    setSelectedUserId('');
    setManualUserId('');
  }, [group.id, group.name, group.description]);

  const memberIds = new Set(group.members.map((m) => m.id));
  const nonMembers = availableUsers.filter((u) => !memberIds.has(u.id));

  const handleSave = async (event: FormEvent) => {
    event.preventDefault();
    const trimmedDesc = description.trim();
    const payload: { name?: string; description?: string | null } = {
      description: trimmedDesc.length > 0 ? trimmedDesc : null,
    };
    if (!group.isSystem && name.trim() !== group.name) {
      payload.name = name.trim();
    }
    await onUpdate(group.id, payload);
  };

  const handleAddMemberSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const targetId = canReadUsers ? selectedUserId : manualUserId.trim();
    if (!targetId) {
      return;
    }
    await onAddMember(group.id, targetId);
    setSelectedUserId('');
    setManualUserId('');
  };

  return (
    <section
      aria-label={`Dettagli gruppo ${group.name}`}
      className="rounded-2xl border border-borderSubtle bg-surface p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-borderSubtle pb-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h2 className="font-mono text-base font-semibold text-[#F8FAFC]">{group.name}</h2>
            {group.isSystem ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-suitePrimary/30 bg-suitePrimary/10 px-2.5 py-0.5 text-xs font-medium text-suiteBright">
                <Lock className="h-3 w-3" aria-hidden="true" />
                Sistema
              </span>
            ) : (
              <span className="rounded-full border border-borderSubtle bg-elevated px-2.5 py-0.5 text-xs font-medium text-[#94A3B8]">
                Personalizzato
              </span>
            )}
          </div>
          <p className="text-xs text-[#94A3B8]">
            {group.isSystem
              ? 'Gruppo di sistema: il nome e la rimozione sono protetti.'
              : 'Gruppo personalizzato: puoi rinominarlo, modificarne la descrizione o eliminarlo se vuoto.'}
          </p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Chiudi dettagli gruppo"
          className="rounded-lg border border-borderSubtle bg-elevated p-1.5 text-[#94A3B8] transition-colors hover:border-borderHover hover:text-[#F8FAFC]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {error ? (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-xs text-danger"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSave(e)} className="mt-5 space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="edit-group-name"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Nome gruppo
            </label>
            <input
              id="edit-group-name"
              type="text"
              value={name}
              disabled={group.isSystem || busy}
              onChange={(e) => setName(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="edit-group-description"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              Descrizione
            </label>
            <input
              id="edit-group-description"
              type="text"
              value={description}
              disabled={busy}
              placeholder="Descrizione opzionale"
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-60"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="submit"
            disabled={busy}
            className="rounded-xl bg-suitePrimary px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-suiteBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
          >
            Salva modifiche
          </button>

          {!group.isSystem ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => void onDelete(group.id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2 text-xs font-medium text-danger transition-colors hover:bg-danger/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Elimina gruppo</span>
            </button>
          ) : null}
        </div>
      </form>

      <div className="mt-6 border-t border-borderSubtle pt-5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-suiteBright" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Membri ({group.members.length})
            </h3>
          </div>
        </div>

        <form
          onSubmit={(e) => void handleAddMemberSubmit(e)}
          className="mt-3 flex flex-wrap items-end gap-3"
        >
          {canReadUsers ? (
            <div className="min-w-[220px] flex-1">
              <label
                htmlFor="add-member-select"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Aggiungi utente
              </label>
              <select
                id="add-member-select"
                value={selectedUserId}
                disabled={busy || nonMembers.length === 0}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:opacity-60"
              >
                <option value="">
                  {nonMembers.length === 0
                    ? 'Tutti gli utenti sono già membri'
                    : 'Seleziona un utente…'}
                </option>
                {nonMembers.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.email} ({u.role})
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="min-w-[220px] flex-1">
              <label
                htmlFor="add-member-id"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                ID utente (UUID)
              </label>
              <input
                id="add-member-id"
                type="text"
                value={manualUserId}
                disabled={busy}
                placeholder="es. 00000000-0000-0000-0000-000000000000"
                onChange={(e) => setManualUserId(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 font-mono text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={busy || (canReadUsers ? !selectedUserId : !manualUserId.trim())}
            className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright disabled:cursor-not-allowed disabled:opacity-50"
          >
            <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Aggiungi membro</span>
          </button>
        </form>

        {group.members.length === 0 ? (
          <p className="mt-4 rounded-xl border border-borderSubtle bg-elevated/50 px-4 py-3 text-xs text-[#94A3B8]">
            Nessun utente assegnato a questo gruppo.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-borderSubtle rounded-xl border border-borderSubtle bg-elevated/40">
            {group.members.map((member) => (
              <li
                key={member.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[#F8FAFC]">{member.email}</span>
                  <span className="rounded-full bg-surface px-2 py-0.5 font-mono text-[11px] text-[#94A3B8]">
                    {member.role}
                  </span>
                  {!member.isActive ? (
                    <span className="rounded-full border border-danger/30 bg-danger/10 px-2 py-0.5 text-[11px] text-danger">
                      Disattivato
                    </span>
                  ) : null}
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void onRemoveMember(group.id, member.id)}
                  aria-label={`Rimuovi ${member.email} dal gruppo`}
                  className="rounded-lg border border-borderSubtle bg-surface px-2.5 py-1 text-xs text-[#94A3B8] transition-colors hover:border-danger/40 hover:text-danger disabled:opacity-50"
                >
                  Rimuovi
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
