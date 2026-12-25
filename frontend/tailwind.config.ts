import type { Config } from "tailwindcss";

export default {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#0b1628",
          900: "#111d32",
          800: "#16243d",
          700: "#1e3354",
        },
        steel: {
          50: "#f6f7f9",
          100: "#eceef2",
          200: "#d5dbe3",
          300: "#b3bdca",
          400: "#8a97a8",
          500: "#6b7a8d",
          600: "#566273",
          700: "#46505e",
          800: "#3c444f",
          900: "#353b44",
        },
        brand: {
          DEFAULT: "#2f6f91",
          light: "#e8f1f5",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        panel: "0 1px 2px rgba(16, 24, 40, 0.04), 0 1px 3px rgba(16, 24, 40, 0.06)",
      },
    },
  },
  plugins: [],
} satisfies Config;
