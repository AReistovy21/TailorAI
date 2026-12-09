// Layout ported from LearnHarness components/settings/settings-dialog.tsx and plugin-settings-rows.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { usePageTransitionPref } from '@/features/page-transition/pagePref';
import { SettingsRow, SettingsSection, SettingsSegmentedControl, Toggle } from '@/components/ui/settings-controls';
import { useLanguage, useT, type Language } from '@/lib/i18n';
import { AiSettingsSection } from './AiSettingsSection';
import { DriveSettingsSection } from './DriveSettingsSection';
import { CalendarSettingsSection } from '@/features/calendar/CalendarSettingsSection';

export function SettingsPage() {
  const t = useT();
  const { language, setLanguage } = useLanguage();
  const [animated, setAnimated] = usePageTransitionPref();
  return (
    <div className="mx-auto max-w-3xl divide-y divide-border/60">
      <header className="px-6 pb-5 pt-2">
        <h1 className="font-title text-2xl">{t.settings.heading}</h1>
        <p className="mt-1 text-xs text-muted-foreground">{t.settings.subtitle}</p>
      </header>

      <SettingsSection id="general-heading" title={t.settings.generalTitle} testid="section-general">
        <SettingsRow label={t.settings.pageTransition.label} hint={t.settings.pageTransition.description}>
          <Toggle checked={animated} label={t.settings.pageTransition.label} onChange={setAnimated} />
        </SettingsRow>
        <SettingsRow label={t.languageSwitch.groupLabel}>
          <SettingsSegmentedControl<Language>
            label={t.languageSwitch.groupLabel}
            value={language}
            onChange={setLanguage}
            options={[
              { value: 'it', label: t.languageSwitch.itLabel },
              { value: 'en', label: t.languageSwitch.enLabel },
            ]}
          />
        </SettingsRow>
      </SettingsSection>

      <AiSettingsSection />

      <DriveSettingsSection />

      <CalendarSettingsSection />
    </div>
  );
}
