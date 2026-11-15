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
        'border-subtle': '#1E2433',
        'border-hover': '#2D364D',
        'suite-primary': '#2563EB',
        'suite-bright': '#60A5FA',
        'fit-primary': '#0EA5E9',
        'fit-bright': '#38BDF8',
        'status-success': '#10B981',
        'status-warning': '#F59E0B',
        'status-danger': '#EF4444',
        'status-info': '#38BDF8',
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};

export default config;
