import { useT } from '@/lib/i18n';
import { useHfToken } from '../hooks/useHfToken';
import { HfTokenCard } from './HfTokenCard';

export function SettingsPage() {
  const t = useT();
  const hfTokenState = useHfToken();

  return (
    <section className="space-y-6">
      <header className="space-y-1.5">
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
          {t.settings.heading}
        </h1>
        <p className="text-[13px] text-muted">{t.settings.subtitle}</p>
      </header>

      <HfTokenCard state={hfTokenState} />
    </section>
  );
}
