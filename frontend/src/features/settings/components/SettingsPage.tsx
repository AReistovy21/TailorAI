import { usePageTransitionPref } from '@/features/page-transition/pagePref';
import { useT } from '@/lib/i18n';
import { AiSettingsSection } from './AiSettingsSection';

export function SettingsPage() {
  const t = useT();
  const [animated, setAnimated] = usePageTransitionPref();
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold text-ink">{t.nav.settings}</h1>
        <p className="text-[13px] text-muted-foreground">{t.settings.subtitle}</p>
      </header>

      <AiSettingsSection />

      <label className="flex items-start gap-3 rounded-panel border border-border bg-surface p-5">
        <input
          type="checkbox"
          checked={animated}
          onChange={(e) => setAnimated(e.target.checked)}
          className="mt-1 h-4 w-4 rounded border-borderRaised bg-elevated text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
        <span>
          <span className="block text-sm font-medium text-ink">
            {t.settings.pageTransition.label}
          </span>
          <span className="block text-[13px] text-muted-foreground">
            {t.settings.pageTransition.description}
          </span>
        </span>
      </label>
    </div>
  );
}
