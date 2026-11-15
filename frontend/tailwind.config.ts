import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0B0D12',
        sidebar: '#0E1118',
        surface: '#131722',
        elevated: '#181D2A',
        borderSubtle: '#1E2433',
        borderHover: '#2D364D',
        fitPrimary: '#0EA5E9',
        fitBright: '#38BDF8',
        suitePrimary: '#2563EB',
        suiteBright: '#60A5FA',
        statusSuccess: '#10B981',
        statusWarning: '#F59E0B',
        statusDanger: '#EF4444',
        statusInfo: '#38BDF8',
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
    },
  },
  plugins: [],
};

export default config;
