import { AlertCircle, Layers, RefreshCw } from 'lucide-react';
import { describeFamily } from '../format';
import type { AsyncStatus } from '../hooks/useCatalogBrowser';
import type { Family, FamilyId } from '../schemas';

export interface FamilyPickerProps {
  families: Family[];
  status: AsyncStatus;
  errorMessage: string | null;
  selectedFamily: FamilyId | null;
  onSelectFamily: (family: FamilyId) => void;
  onRetry: () => Promise<void>;
}

export function FamilyPicker({
  families,
  status,
  errorMessage,
  selectedFamily,
  onSelectFamily,
  onRetry,
}: FamilyPickerProps) {
  return (
    <section aria-labelledby="setup-family-heading" className="space-y-3">
      <div className="flex items-center gap-2">
        <Layers className="h-4 w-4 text-primaryBright" aria-hidden="true" />
        <h2
          id="setup-family-heading"
          className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
        >
          Famiglia di modelli
        </h2>
      </div>

      {status === 'loading' ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Caricamento famiglie di modelli…
        </div>
      ) : null}

      {status === 'error' ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-statusDanger/40 bg-statusDanger/10 p-6 text-sm text-statusDanger"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage ?? 'Errore durante il caricamento delle famiglie.'}</span>
          </div>
          <button
            type="button"
            onClick={() => void onRetry()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-borderSubtle bg-elevated px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Riprova</span>
          </button>
        </div>
      ) : null}

      {status === 'ready' && families.length === 0 ? (
        <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
          Nessuna famiglia di modelli configurata.
        </div>
      ) : null}

      {status === 'ready' && families.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {families.map((family) => {
            const isSelected = selectedFamily === family.id;
            return (
              <button
                key={family.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelectFamily(family.id)}
                className={`rounded-2xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright ${
                  isSelected
                    ? 'border-primary bg-primary/10 text-[#F8FAFC]'
                    : 'border-borderSubtle bg-surface text-[#94A3B8] hover:border-borderHover hover:text-[#F8FAFC]'
                }`}
              >
                <span translate="no" className="block text-sm font-semibold text-[#F8FAFC]">
                  {family.label}
                </span>
                <span className="mt-1 block text-xs text-[#94A3B8]">
                  {describeFamily(family.id)}
                </span>
              </button>
            );
          })}
        </div>
      ) : null}
    </section>
  );
}
