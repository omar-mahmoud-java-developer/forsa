/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "hsl(var(--bg))",
        panel: "hsl(var(--panel))",
        ink: "hsl(var(--ink))",
        muted: "hsl(var(--muted))",
        line: "hsl(var(--line))",
        accent: { DEFAULT: "hsl(var(--accent))", fg: "hsl(var(--accent-fg))", soft: "hsl(var(--accent-soft))" },
        signal: "hsl(var(--signal))",
        good: "hsl(var(--good))",
        warn: "hsl(var(--warn))",
        bad: "hsl(var(--bad))",
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "Noto Sans Arabic", "Noto Sans", "Tahoma", "system-ui", "sans-serif"],
        display: ["Georgia", "Noto Naskh Arabic", "serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      borderRadius: { xl: "14px", "2xl": "20px" },
      boxShadow: { card: "0 1px 0 hsl(var(--line)), 0 8px 24px -18px hsl(var(--ink) / 0.35)" },
    },
  },
  plugins: [],
};
