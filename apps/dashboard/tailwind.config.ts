import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#08080b",
          900: "#0b0b0f",
          850: "#0f0f14",
          800: "#141419",
          750: "#1a1a21",
          700: "#22222b",
          600: "#2e2e39",
        },
        accent: {
          50: "#f4f1ff",
          100: "#eae5ff",
          200: "#d7ceff",
          300: "#b9abff",
          400: "#9a86ff",
          500: "#7c63f6",
          600: "#6848e3",
          700: "#5635c4",
          800: "#472b9f",
          900: "#3b2581",
        },
        bone: {
          50: "#f7f4ed",
          100: "#efeae0",
          200: "#ddd6c7",
          300: "#c5bdac",
          400: "#9f9788",
          500: "#7d766a",
          600: "#5c574e",
        },
        positive: "#7dd3a8",
        warning: "#e8b45a",
        danger: "#ef8b84",
      },
      fontFamily: {
        sans: [
          "DM Sans Variable",
          "DM Sans",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "sans-serif",
        ],
        display: [
          "Instrument Serif",
          "Iowan Old Style",
          "Palatino Linotype",
          "Georgia",
          "serif",
        ],
        mono: [
          "JetBrains Mono Variable",
          "JetBrains Mono",
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "monospace",
        ],
      },
      boxShadow: {
        card: "0 1px 0 0 rgba(255,255,255,0.035) inset",
        paper:
          "0 1px 0 rgba(255,255,255,0.5) inset, 0 40px 80px -30px rgba(0,0,0,0.75), 0 12px 24px -12px rgba(0,0,0,0.45)",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        rise: {
          from: { opacity: "0", transform: "translateY(16px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "line-draw": {
          from: { strokeDashoffset: "1200" },
          to: { strokeDashoffset: "0" },
        },
        "descent": {
          from: { strokeDashoffset: "900" },
          to: { strokeDashoffset: "0" },
        },
        "drift": {
          "0%, 100%": { transform: "translate3d(0,0,0) rotate(-3deg)" },
          "50%": { transform: "translate3d(0,-8px,0) rotate(-2.4deg)" },
        },
        "pulse-soft": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.4" },
        },
      },
      animation: {
        "fade-in": "fade-in 0.25s ease-out both",
        rise: "rise 0.7s cubic-bezier(0.2, 0.7, 0.2, 1) both",
        "line-draw": "line-draw 2.4s cubic-bezier(0.25, 0.8, 0.25, 1) both",
        descent: "descent 2.1s cubic-bezier(0.25, 0.8, 0.25, 1) both",
        drift: "drift 9s ease-in-out infinite",
        "pulse-soft": "pulse-soft 2.4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
