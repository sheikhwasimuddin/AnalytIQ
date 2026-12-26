/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        display: ["Space Grotesk", "Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        paper: {
          DEFAULT: "#F7F8FA",
          pure: "#FFFFFF",
          dim: "#ECEEF2",
        },
        ink: {
          DEFAULT: "#101114",
          soft: "#3A3D45",
          muted: "#646975",
          950: "#0C0D10",
          900: "#14161B",
          800: "#1E2128",
        },
        sci: {
          DEFAULT: "#004CFF",
          hover: "#003AD1",
          soft: "#E8EEFF",
          dark: "#3B78FF",
        },
        hairline: {
          DEFAULT: "#DDE1E8",
          dark: "#2A2E38",
        },
        brand: {
          50: "#E8EEFF",
          100: "#D1DEFF",
          200: "#A3BDFF",
          300: "#759CFF",
          400: "#3B78FF",
          500: "#004CFF",
          600: "#004CFF",
          700: "#003AD1",
          800: "#002B9E",
          900: "#001C6B",
        },
      },
      boxShadow: {
        brutal: "4px 4px 0px 0px #101114",
        "brutal-sm": "2px 2px 0px 0px #101114",
        "brutal-lg": "6px 6px 0px 0px #101114",
        "brutal-blue": "4px 4px 0px 0px #004CFF",
        "brutal-dark": "4px 4px 0px 0px #3B78FF",
        "brutal-dark-sm": "2px 2px 0px 0px #2F3440",
        card: "4px 4px 0px 0px #101114",
        "card-dark": "4px 4px 0px 0px #000000",
      },
    },
  },
  plugins: [],
};
