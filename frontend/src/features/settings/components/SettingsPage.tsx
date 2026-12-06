import { GlassBackdrop } from '@/components/ui/GlassBackdrop';
import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { InferenceProfilesPage } from '@/features/inference-profiles/components/InferenceProfilesPage';
import { usePageTransitionPref } from '@/features/page-transition/pagePref';
import { useT } from '@/lib/i18n';
import { useHfToken } from '../hooks/useHfToken';
import { HfTokenCard } from './HfTokenCard';

type SettingsSection = 'account' | 'inference-profiles';

function AccountSection() {
  const t = useT();
  const hfTokenState = useHfToken();
  const [animated, setAnimated] = usePageTransitionPref();
  return (
    <div className="space-y-6">
      <HfTokenCard state={hfTokenState} />
      <label className="quant-glass-panel flex items-start gap-3 p-4">
        <input
          type="checkbox"
          checked={animated}
          onChange={(e) => setAnimated(e.target.checked)}
          className="mt-1"
        />
        <span>
          <span className="block text-sm font-medium text-ink">{t.settings.pageTransition.label}</span>
          <span className="block text-[13px] text-muted">{t.settings.pageTransition.description}</span>
        </span>
      </label>
    </div>
  );
}

export function SettingsPage() {
  const t = useT();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeSection: SettingsSection =
    searchParams.get('section') === 'inference-profiles' ? 'inference-profiles' : 'account';

  const tabs = useMemo<readonly SectionTabItem<SettingsSection>[]>(
    () => [
      { id: 'account', label: t.settings.accountTabLabel },
      { id: 'inference-profiles', label: t.settings.inferenceProfilesTabLabel },
    ],
    [t.settings.accountTabLabel, t.settings.inferenceProfilesTabLabel],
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
    <section className="relative min-h-[calc(100vh-4rem)] overflow-hidden">
      <GlassBackdrop />
      <div className="relative z-10 space-y-6">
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
        {activeSection === 'account' ? <AccountSection /> : <InferenceProfilesPage />}
      </SectionTabs>
    </div>
    </section>
  );
}
