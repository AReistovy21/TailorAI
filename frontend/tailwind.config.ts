import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        page: 'var(--color-page)',
        canvas: 'var(--color-page)',
        sidebar: 'var(--color-sidebar)',
        surface: 'var(--color-surface)',
        raised: 'var(--color-raised)',
        elevated: 'var(--color-raised)',
        border: 'var(--color-border)',
        borderSubtle: 'var(--color-border)',
        borderRaised: 'var(--color-border-raised)',
        borderHover: 'var(--color-border-raised)',
        ink: 'var(--color-text)',
        muted: 'var(--color-muted)',
        faint: 'var(--color-faint)',
        accent: 'var(--color-accent)',
        primary: 'var(--color-accent)',
        primaryBright: 'var(--color-accent)',
        brand: 'var(--color-brand)',
        ok: 'var(--color-ok)',
        warn: 'var(--color-warn)',
        danger: 'var(--color-error)',
        statusSuccess: 'var(--color-ok)',
        statusWarning: 'var(--color-warn)',
        statusDanger: 'var(--color-error)',
        statusInfo: 'var(--color-accent)',
        bannerErrorBg: 'var(--color-banner-error-bg)',
        bannerErrorBorder: 'var(--color-banner-error-border)',
        bannerErrorTitle: 'var(--color-banner-error-title)',
        bannerWarnBg: 'var(--color-banner-warn-bg)',
        bannerWarnBorder: 'var(--color-banner-warn-border)',
        bannerWarnTitle: 'var(--color-banner-warn-title)',
        glowSky: 'var(--color-glow-sky)',
        glowIndigo: 'var(--color-glow-indigo)',
        glowEmerald: 'var(--color-glow-emerald)',
        glowRose: 'var(--color-glow-rose)',
      },
      borderRadius: {
        'auth-card': '20px',
        panel: '16px',
        field: '12px',
        control: '10px',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
};

export default config;
