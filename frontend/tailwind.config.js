/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      // Theme colours for the back office. The variables are only defined inside
      // .backoffice (see index.css); elsewhere these classes stay without effect,
      // exactly as before. border/input/ring fall back to Tailwind's defaults.
      colors: {
        border: 'hsl(var(--border, 220 13% 91%) / <alpha-value>)',
        input: 'hsl(var(--input, 220 13% 91%) / <alpha-value>)',
        ring: 'hsl(var(--ring, 217 91% 60%) / <alpha-value>)',
        background: 'hsl(var(--background) / <alpha-value>)',
        foreground: 'hsl(var(--foreground) / <alpha-value>)',
        ...Object.fromEntries(['primary', 'secondary', 'destructive', 'muted', 'accent', 'popover', 'card'].map((name) => [
          name,
          { DEFAULT: `hsl(var(--${name}) / <alpha-value>)`, foreground: `hsl(var(--${name}-foreground) / <alpha-value>)` },
        ])),
      },
    },
  },
  plugins: [],
};
