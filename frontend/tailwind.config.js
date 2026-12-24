/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        navy: {
          800: '#1E293B',
          900: '#111827',
          950: '#0B1220',
        },
        brand: {
          primary: '#111827',
          sidebar: '#0B1220',
          accent: '#6366F1',
          cyan: '#06B6D4',
        },
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(17, 24, 39, 0.04), 0 1px 3px 0 rgba(17, 24, 39, 0.03)',
        'card-hover':
          '0 4px 12px -2px rgba(17, 24, 39, 0.06), 0 2px 6px -2px rgba(17, 24, 39, 0.04)',
      },
    },
  },
  plugins: [],
};
