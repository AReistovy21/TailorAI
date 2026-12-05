import { Plus } from 'lucide-react';
import { type KeyboardEvent, useRef } from 'react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { ModelProvider } from '../schemas';
import { DriverIcon } from './DriverIcon';

export interface ProviderListPaneProps {
  providers: readonly ModelProvider[];
  selectedId: string | null;
  isAddMode: boolean;
  togglingIds: Record<string, boolean>;
  onSelect: (providerId: string) => void;
  onToggleEnabled: (provider: ModelProvider) => void;
  onOpenAdd: () => void;
}

export function ProviderListPane({
  providers,
  selectedId,
  isAddMode,
  togglingIds,
  onSelect,
  onToggleEnabled,
  onOpenAdd,
}: ProviderListPaneProps) {
  const t = useT();
  const optionRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const handleOptionKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (providers.length === 0) {
      return;
    }
    let nextIndex: number | null = null;
    if (event.key === 'ArrowDown') {
      nextIndex = (index + 1) % providers.length;
    } else if (event.key === 'ArrowUp') {
      nextIndex = (index - 1 + providers.length) % providers.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = providers.length - 1;
    }
    if (nextIndex === null) {
      return;
    }
    const nextProvider = providers[nextIndex];
    if (!nextProvider) {
      return;
    }
    event.preventDefault();
    onSelect(nextProvider.id);
    optionRefs.current[nextIndex]?.focus();
  };

  return (
    <div className="flex w-full shrink-0 flex-col border-b border-border md:w-[270px] md:border-b-0 md:border-r md:border-border">
      {providers.length > 0 ? (
        <div
          role="listbox"
          aria-label={t.settings.modelProviders.listAriaLabel}
          className="divide-y divide-border"
        >
          {providers.map((provider, index) => {
            const isSelected = !isAddMode && provider.id === selectedId;
            const isToggling = Boolean(togglingIds[provider.id]);
            const driverLabel = t.settings.modelProviders.drivers[provider.driver];
            const statusText = provider.enabled
              ? t.settings.modelProviders.statuses[provider.status]
              : t.settings.modelProviders.disabledStatus;

            return (
              <div
                key={provider.id}
                className={cn(
                  'flex items-center justify-between gap-2 px-3.5 py-3 transition-colors',
                  isSelected ? 'bg-white/[0.06]' : 'hover:bg-white/[0.03]',
                  !provider.enabled && 'opacity-60',
                )}
              >
                <button
                  ref={(el) => {
                    optionRefs.current[index] = el;
                  }}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  tabIndex={isSelected || (!selectedId && index === 0) ? 0 : -1}
                  onClick={() => onSelect(provider.id)}
                  onKeyDown={(event) => handleOptionKeyDown(event, index)}
                  className="flex min-w-0 flex-1 items-start gap-2.5 rounded-control text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <DriverIcon
                    driver={provider.driver}
                    className="mt-0.5 h-4 w-4 shrink-0 text-muted"
                  />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-baseline gap-1.5">
                      <span className="truncate text-[13.5px] font-semibold text-ink">
                        {provider.label}
                      </span>
                      <span
                        translate="no"
                        className="shrink-0 font-mono text-[11px] text-faint"
                      >
                        {driverLabel}
                      </span>
                    </span>
                    <span className="mt-0.5 block truncate text-[12px] text-muted">
                      {statusText}
                    </span>
                  </span>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={provider.enabled}
                  aria-label={t.settings.modelProviders.enabledSwitchAria.replace(
                    '{label}',
                    provider.label,
                  )}
                  disabled={isToggling}
                  onClick={() => onToggleEnabled(provider)}
                  className={cn(
                    'relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50',
                    provider.enabled
                      ? 'border-accent/60 bg-accent'
                      : 'border-borderRaised bg-raised',
                  )}
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      'inline-block h-3.5 w-3.5 rounded-full bg-page transition-transform motion-reduce:transition-none',
                      provider.enabled ? 'translate-x-4' : 'translate-x-0.5',
                    )}
                  />
                </button>
              </div>
            );
          })}
        </div>
      ) : null}

      <button
        type="button"
        onClick={onOpenAdd}
        className={cn(
          'flex w-full items-center gap-2 border-t border-border px-3.5 py-3 text-left text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
          isAddMode
            ? 'bg-white/[0.06] text-ink'
            : 'text-muted hover:bg-white/[0.03] hover:text-ink',
        )}
      >
        <Plus className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{t.settings.modelProviders.addButton}</span>
      </button>
    </div>
  );
}
