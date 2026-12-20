/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: 'var(--bg-main)',
          panel: 'var(--bg-panel)',
          panel2: 'var(--bg-panel-elevated)',
          border: 'var(--border-main)',
          text: 'var(--text-primary)',
          muted: 'var(--text-muted)',
          gain: 'var(--color-gain)',
          loss: 'var(--color-loss)',
          warn: 'var(--color-warn)',
          accent: 'var(--color-accent)',
          ml: 'var(--color-ml)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
};
