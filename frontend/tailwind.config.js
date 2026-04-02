/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        'dk-bg':       '#0D1117',
        'dk-surface':  '#161B22',
        'dk-surface2': '#1C2333',
        'dk-border':   '#21262D',
        'dk-text':     '#E6EDF3',
        'dk-muted':    '#8B949E',
        'dk-dim':      '#6E7681',
        'dk-accent':   '#4F8EF7',
        'dk-gain':     '#00C853',
        'dk-loss':     '#FF1744',
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', '"Fira Code"', '"Cascadia Code"', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
