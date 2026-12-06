import { useCallback, useState } from 'react';
import { useT } from '@/lib/i18n';
import { useInferenceProfiles } from '../hooks/useInferenceProfiles';
import type {
  InferenceProfile,
  InferenceProfileCreate,
  InferenceProfileUpdate,
} from '../schemas';
import { DeleteProfileDialog } from './DeleteProfileDialog';
import { InferenceProfileFormPanel } from './InferenceProfileFormPanel';
import { InferenceProfilesListPanel } from './InferenceProfilesListPanel';

type ViewState =
  | { mode: 'list' }
  | { mode: 'create' }
  | { mode: 'edit'; profile: InferenceProfile };

export function InferenceProfilesPage() {
  const t = useT();
  const state = useInferenceProfiles();
  const [view, setView] = useState<ViewState>({ mode: 'list' });
  const [deletingProfile, setDeletingProfile] = useState<InferenceProfile | null>(null);

  const handleOpenCreate = useCallback(() => {
    state.clearFormErrors();
    state.clearActionError();
    setView({ mode: 'create' });
  }, [state]);

  const handleOpenEdit = useCallback(
    (profile: InferenceProfile) => {
      state.clearFormErrors();
      state.clearActionError();
      setView({ mode: 'edit', profile });
    },
    [state],
  );

  const handleCancelForm = useCallback(() => {
    state.clearFormErrors();
    setView({ mode: 'list' });
  }, [state]);

  const handleSubmitCreate = useCallback(
    async (payload: InferenceProfileCreate) => {
      const ok = await state.createProfile(payload);
      if (ok) {
        setView({ mode: 'list' });
      }
    },
    [state],
  );

  const handleSubmitUpdate = useCallback(
    async (profileId: string, payload: InferenceProfileUpdate) => {
      const ok = await state.patchProfile(profileId, payload);
      if (ok) {
        setView({ mode: 'list' });
      }
    },
    [state],
  );

  const handleConfirmDelete = useCallback(async () => {
    if (!deletingProfile) {
      return;
    }
    const targetId = deletingProfile.id;
    await state.removeProfile(targetId);
    setDeletingProfile(null);
  }, [deletingProfile, state]);

  const handleCancelDelete = useCallback(() => {
    setDeletingProfile(null);
  }, []);

  const isFormOpen = view.mode === 'create' || view.mode === 'edit';

  return (
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <div className="quant-glass-blobs quant-glass-blobs--page" aria-hidden="true">
        <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
        <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
        <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
        <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
      </div>

      <div className="relative z-10 space-y-6">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {t.inferenceProfiles.heading}
          </h1>
          <p className="mt-1 text-sm text-muted">{t.inferenceProfiles.subtitle}</p>
        </header>

        {isFormOpen && state.status !== 'error' ? (
          <InferenceProfileFormPanel
            mode={view.mode}
            editingProfile={view.mode === 'edit' ? view.profile : null}
            engines={state.engines}
            savedProfiles={state.profiles}
            isSaving={state.isSaving}
            formBannerError={state.formBannerError}
            nameTakenError={state.nameTakenError}
            serverValidationErrors={state.serverValidationErrors}
            onClearErrors={state.clearFormErrors}
            onCancel={handleCancelForm}
            onSubmitCreate={handleSubmitCreate}
            onSubmitUpdate={handleSubmitUpdate}
          />
        ) : (
          <InferenceProfilesListPanel
            profiles={state.profiles}
            total={state.total}
            offset={state.offset}
            pageSize={state.pageSize}
            engines={state.engines}
            status={state.status}
            isRefreshing={state.isRefreshing}
            error={state.error}
            actionError={state.actionError}
            onDismissActionError={state.clearActionError}
            onPageChange={state.setOffset}
            onRefresh={state.refresh}
            onCreateClick={handleOpenCreate}
            onEditClick={handleOpenEdit}
            onDeleteClick={(profile) => setDeletingProfile(profile)}
          />
        )}
      </div>

      <DeleteProfileDialog
        profile={deletingProfile}
        isDeleting={state.isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={handleCancelDelete}
      />
    </section>
  );
}
