import { useCallback, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { FirstAnswerPage } from '@/features/chat/components/FirstAnswerPage';
import { VerificationPage } from '@/features/verification/components/VerificationPage';
import { useT } from '@/lib/i18n';

type HarnessTab = 'prova' | 'verifica';

export function HarnessPage() {
  const t = useT();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeTab: HarnessTab =
    searchParams.get('tab') === 'verifica' ? 'verifica' : 'prova';

  const tabs = useMemo<readonly SectionTabItem<HarnessTab>[]>(
    () => [
      { id: 'prova', label: t.harness.provaTabLabel },
      { id: 'verifica', label: t.harness.verificaTabLabel },
    ],
    [t.harness.provaTabLabel, t.harness.verificaTabLabel],
  );

  const selectTab = useCallback(
    (tab: HarnessTab) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', tab);
        if (tab === 'prova') {
          next.delete('vtab');
        }
        return next;
      });
    },
    [setSearchParams],
  );

  return (
    <section className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-1.5">
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
            {t.harness.heading}
          </h1>
          <p className="text-sm text-muted">{t.harness.subtitle}</p>
        </div>
        <Link
          to="/harness/studio"
          className="inline-flex items-center rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {t.studio.linkLabel}
        </Link>
      </header>

      <SectionTabs
        idPrefix="harness"
        ariaLabel={t.harness.tabListLabel}
        tabs={tabs}
        activeTab={activeTab}
        onSelectTab={selectTab}
      >
        {activeTab === 'prova' ? <FirstAnswerPage /> : <VerificationPage embedded />}
      </SectionTabs>
    </section>
  );
}
