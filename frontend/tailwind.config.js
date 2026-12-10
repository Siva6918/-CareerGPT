/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)",
        surface: "var(--surface)",
        "surface-2": "var(--surface-2)",
        primary: "var(--primary)",
        "primary-bright": "var(--primary-bright)",
        gold: "var(--gold)",
        text: "var(--text)",
        muted: "var(--muted)",
        success: "var(--success)",
        warn: "var(--warn)",
        danger: "var(--danger)",
      },
      fontFamily: {
        anta: ['"Anta"', "system-ui", "sans-serif"],
        ballet: ['"Ballet"', "cursive"],
        hand: ['"Patrick Hand"', "cursive"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
    },
  },
  plugins: [],
};
