/** @type {import('tailwindcss').Config} */
// Auriga GEO design tokens — aligned to the Auriga IT brand kit.
// Primary blue #0088FE is the signature mark colour; UI interactive blue is a
// hair deeper (#0A74E0) so button labels keep accessible contrast on white.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#0A74E0", // accessible interactive blue (buttons, links, accents)
          mark: "#0088FE",    // exact Auriga logo blue — logos & highlight numbers
          dark: "#0057B8",    // hover
          deep: "#003E8F",    // pressed / deep accents
          light: "#42A5F5",
          tint: "#EAF4FE",    // soft panel background
        },
        accent: "#FF8C00", // Auriga orange — energy / secondary highlight
        canvas: "#F7FAFF", // airy near-white with a cool blue cast
        surface: "#FFFFFF",
        ink: { DEFAULT: "#111827", muted: "#5B6472" },
        // data-semantic
        positive: "#00A86B",
        neutral: "#9CA3AF",
        negative: "#E63946",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["Fira Code", "ui-monospace", "monospace"],
      },
      borderRadius: { card: "12px" },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,0.04), 0 1px 3px rgba(16,24,40,0.06)",
        soft: "0 4px 20px -4px rgba(16,24,40,0.08), 0 2px 8px -2px rgba(16,24,40,0.04)",
        lift: "0 12px 40px -8px rgba(10,116,224,0.18)",
      },
    },
  },
  plugins: [],
};
