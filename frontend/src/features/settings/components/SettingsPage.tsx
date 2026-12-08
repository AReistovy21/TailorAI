import { GlassBackdrop } from '@/components/ui/GlassBackdrop';
import { usePageTransitionPref } from '@/features/page-transition/pagePref';
import { useT } from '@/lib/i18n';

export function SettingsPage() {
  const t = useT();
  const [animated, setAnimated] = usePageTransitionPref();
  return (
    <>
      <GlassBackdrop />
      <div className="relative mx-auto max-w-3xl space-y-6 p-6">
        <h1 className="text-xl font-semibold text-ink">{t.nav.settings}</h1>
        <label className="quant-glass-panel flex items-start gap-3 p-4">
          <input
            type="checkbox"
            checked={animated}
            onChange={(e) => setAnimated(e.target.checked)}
            className="mt-1"
          />
          <span>
            <span className="block text-sm font-medium text-ink">
              {t.settings.pageTransition.label}
            </span>
            <span className="block text-[13px] text-muted">
              {t.settings.pageTransition.description}
            </span>
          </span>
        </label>
      </div>
    </>
  );
}
