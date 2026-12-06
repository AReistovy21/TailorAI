import { type KeyboardEvent, type ReactNode, useCallback, useRef } from 'react';
import { cn } from '@/lib/utils';

export interface SectionTabItem<T extends string> {
  id: T;
  label: string;
}

export interface SectionTabsProps<T extends string> {
  idPrefix: string;
  ariaLabel: string;
  tabs: readonly SectionTabItem<T>[];
  activeTab: T;
  onSelectTab: (tab: T) => void;
  tabClassName?: string;
  children: ReactNode;
}

export function SectionTabs<T extends string>({
  idPrefix,
  ariaLabel,
  tabs,
  activeTab,
  onSelectTab,
  tabClassName,
  children,
}: SectionTabsProps<T>) {
  const tabRefs = useRef<Partial<Record<T, HTMLButtonElement | null>>>({});

  const handleKeyDown = useCallback(
    (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
      if (tabs.length === 0) {
        return;
      }

      let nextIndex: number | null = null;
      if (event.key === 'ArrowRight') {
        nextIndex = (index + 1) % tabs.length;
      } else if (event.key === 'ArrowLeft') {
        nextIndex = (index - 1 + tabs.length) % tabs.length;
      } else if (event.key === 'Home') {
        nextIndex = 0;
      } else if (event.key === 'End') {
        nextIndex = tabs.length - 1;
      }

      if (nextIndex === null) {
        return;
      }

      const nextTab = tabs[nextIndex];
      if (!nextTab) {
        return;
      }

      event.preventDefault();
      onSelectTab(nextTab.id);
      tabRefs.current[nextTab.id]?.focus();
    },
    [onSelectTab, tabs],
  );

  return (
    <>
      <div role="tablist" aria-label={ariaLabel} className="flex gap-1 border-b border-border">
        {tabs.map((tab, index) => {
          const isSelected = tab.id === activeTab;
          return (
            <button
              key={tab.id}
              ref={(element) => {
                tabRefs.current[tab.id] = element;
              }}
              type="button"
              role="tab"
              id={`${idPrefix}-tab-${tab.id}`}
              aria-selected={isSelected}
              aria-controls={`${idPrefix}-panel-${tab.id}`}
              tabIndex={isSelected ? 0 : -1}
              onClick={() => onSelectTab(tab.id)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={cn(
                'relative -mb-px rounded-t-control border-b-2 px-4 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                tabClassName,
                isSelected
                  ? 'border-accent text-ink'
                  : 'border-transparent text-muted hover:text-ink',
              )}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div
        role="tabpanel"
        id={`${idPrefix}-panel-${activeTab}`}
        aria-labelledby={`${idPrefix}-tab-${activeTab}`}
      >
        {children}
      </div>
    </>
  );
}
