import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { InferenceProfilesPage } from '@/features/inference-profiles/components/InferenceProfilesPage';
import { ModelProvidersSection } from '@/features/model-providers/components/ModelProvidersSection';
import { useT } from '@/lib/i18n';
import { useHfToken } from '../hooks/useHfToken';
import { HfTokenCard } from './HfTokenCard';

type SettingsSection = 'account' | 'inference-profiles' | 'providers';

function HfTokenSection() {
  const hfTokenState = useHfToken();
  return <HfTokenCard state={hfTokenState} />;
}

export function SettingsPage() {
  const t = useT();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawSection = searchParams.get('section');
  const activeSection: SettingsSection =
    rawSection === 'inference-profiles'
      ? 'inference-profiles'
      : rawSection === 'providers'
        ? 'providers'
        : 'account';

  const tabs = useMemo<readonly SectionTabItem<SettingsSection>[]>(
    () => [
      { id: 'account', label: t.settings.accountTabLabel },
      { id: 'inference-profiles', label: t.settings.inferenceProfilesTabLabel },
      { id: 'providers', label: t.settings.providersTabLabel },
    ],
    [
      t.settings.accountTabLabel,
      t.settings.inferenceProfilesTabLabel,
      t.settings.providersTabLabel,
    ],
  );

  const selectSection = useCallback(
    (section: SettingsSection) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (section === 'account') {
          next.delete('section');
        } else {
          next.set('section', section);
        }
        return next;
      });
    },
    [setSearchParams],
  );

  return (
    <section className="space-y-6">
      <header className="space-y-1.5">
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
          {t.settings.heading}
        </h1>
        <p className="text-[13px] text-muted">{t.settings.subtitle}</p>
      </header>

      <SectionTabs
        idPrefix="settings"
        ariaLabel={t.settings.tabListLabel}
        tabs={tabs}
        activeTab={activeSection}
        onSelectTab={selectSection}
      >
        {activeSection === 'account' ? (
          <HfTokenSection />
        ) : activeSection === 'inference-profiles' ? (
          <InferenceProfilesPage />
        ) : (
          <ModelProvidersSection />
        )}
      </SectionTabs>
    </section>
  );
}
