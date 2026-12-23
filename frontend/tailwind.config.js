/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--cs-canvas)',
        surface: 'var(--cs-surface)',
        elevated: 'var(--cs-elevated)',
        hoverbg: 'var(--cs-hover)',
        borderline: 'var(--cs-border)',
        borderstrong: 'var(--cs-border-strong)',
        'cs-text': 'var(--cs-text)',
        'cs-muted': 'var(--cs-muted)',
        'cs-dim': 'var(--cs-dim)',
        cobalt: '#2563EB',
        signal: 'var(--cs-signal)',
        amberlp: 'var(--cs-amber)',
        tealok: 'var(--cs-emerald)',
      },
      fontFamily: {
        display: ['Space Grotesk', 'IBM Plex Sans', 'system-ui', 'sans-serif'],
        sans: ['IBM Plex Sans', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: [
          'JetBrains Mono',
          'Cascadia Code',
          'Segoe UI Historic',
          'Noto Sans Runic',
          'ui-monospace',
          'SFMono-Regular',
          'monospace',
        ],
      },
    },
  },
  plugins: [],
};
