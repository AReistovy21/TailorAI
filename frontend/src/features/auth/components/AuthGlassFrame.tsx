import type { ReactNode } from 'react';
import { LanguageSwitch, useT } from '@/lib/i18n';

export interface AuthGlassFrameProps {
  subtitle: string;
  children: ReactNode;
}

export function AuthGlassFrame({ subtitle, children }: AuthGlassFrameProps) {
  const t = useT();

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-page px-4 py-12">
      {/* Four blurred glow blobs behind the glass circle */}
      <div className="auth-glass-blobs" aria-hidden="true">
        <div className="auth-glass-blob left-[calc(50%-340px)] top-[calc(50%-320px)] h-[320px] w-[320px] bg-glowSky opacity-60" />
        <div className="auth-glass-blob left-[calc(50%+30px)] top-[calc(50%-310px)] h-[280px] w-[280px] bg-glowRose opacity-50" />
        <div className="auth-glass-blob left-[calc(50%+60px)] top-[calc(50%-40px)] h-[340px] w-[340px] bg-glowIndigo opacity-65" />
        <div className="auth-glass-blob left-[calc(50%-280px)] top-[calc(50%+40px)] h-[300px] w-[300px] bg-glowEmerald opacity-50" />
      </div>

      {/* Language switch sits in the glass layer (top right), outside the card */}
      <div className="absolute right-4 top-4 z-20 sm:right-6 sm:top-6">
        <LanguageSwitch />
      </div>

      <div className="relative flex items-center justify-center">
        <div className="auth-glass-circle" aria-hidden="true" />

        <section className="auth-glass-card relative z-10 w-full max-w-[440px] px-7 py-7 sm:w-[440px]">
          <header className="mb-5 space-y-2">
            <img src="/logo-lockup.svg" alt={t.common.appName} className="h-10 w-auto" />
            <p className="text-[12px] text-muted">{subtitle}</p>
          </header>

          {children}

          <footer className="mt-5 text-center text-[11.5px] text-faint">
            {t.auth.footerSecurity}
          </footer>
        </section>
      </div>
    </main>
  );
}
