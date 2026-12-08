import type { ReactNode } from 'react';
import { LanguageSwitch, useT } from '@/lib/i18n';

export interface AuthFrameProps {
  subtitle: string;
  children: ReactNode;
}

export function AuthFrame({ subtitle, children }: AuthFrameProps) {
  const t = useT();

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <div className="absolute right-4 top-4 z-20 sm:right-6 sm:top-6">
        <LanguageSwitch />
      </div>

      <section className="w-full max-w-[440px] rounded-xl border border-border bg-card px-7 py-7">
        <header className="mb-5 space-y-2">
          <img src="/logo-lockup.svg" alt={t.common.appName} className="h-10 w-auto" />
          <p className="text-xs text-muted-foreground">{subtitle}</p>
        </header>

        {children}

        <footer className="mt-5 text-center text-xs text-muted-foreground/70">
          {t.auth.footerSecurity}
        </footer>
      </section>
    </main>
  );
}
