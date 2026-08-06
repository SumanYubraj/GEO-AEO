/** @type {import('tailwindcss').Config} */
// AirPulse design tokens (ui-ux-pro-max "Data-Dense Dashboard" + PRD brand blue).
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#1A56DB", dark: "#1E3A8A", light: "#3B82F6" },
        accent: "#D97706",
        canvas: "#F8FAFC",
        surface: "#FFFFFF",
        ink: { DEFAULT: "#0F172A", muted: "#64748B" },
        // data-semantic (PRD)
        positive: "#166534",
        neutral: "#9CA3AF",
        negative: "#991B1B",
      },
      fontFamily: {
        sans: ["Fira Sans", "system-ui", "sans-serif"],
        mono: ["Fira Code", "ui-monospace", "monospace"],
      },
      borderRadius: { card: "8px" },
      boxShadow: { card: "0 1px 3px rgba(15,23,42,0.08), 0 1px 2px rgba(15,23,42,0.04)" },
    },
  },
  plugins: [],
};
