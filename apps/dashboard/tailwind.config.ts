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
          DEFAULT: "#0f0f0e",
          950: "#0b0b0a",
          900: "#0f0f0e",
          850: "#131312",
          800: "#171716",
          750: "#1d1d1b",
          700: "#242422",
          600: "#32322f",
        },
        accent: {
          50: "#eef0ff",
          100: "#dfe3ff",
          200: "#c4ccff",
          300: "#9eabff",
          400: "#7488ff",
          500: "#4b62ff",
          600: "#2440ff",
          700: "#1a2fe0",
          800: "#1928b5",
          900: "#1a278c",
        },
        bone: {
          50: "#f7f6f1",
          100: "#efeee8",
          200: "#e3e1d9",
          300: "#cfcdc3",
          400: "#a9a79d",
          500: "#807e75",
          600: "#5e5d56",
        },
        signal: {
          400: "#ff7a4d",
          500: "#ff5c28",
          600: "#e94512",
        },
        positive: "#8fd6a8",
        warning: "#f0b44c",
        danger: "#f07d73",
      },
      fontFamily: {
        sans: [
          "Archivo Variable",
          "Archivo",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "sans-serif",
        ],
        display: [
          "Archivo Variable",
          "Archivo",
          "ui-sans-serif",
          "system-ui",
          "sans-serif",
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
        card: "none",
        hard: "10px 10px 0 0 #2440ff",
        hardInk: "8px 8px 0 0 #0f0f0e",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "pulse-soft": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.35" },
        },
        blink: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.15" },
        },
      },
      animation: {
        "fade-in": "fade-in 0.2s ease-out both",
        "pulse-soft": "pulse-soft 2s ease-in-out infinite",
        blink: "blink 1.4s steps(2, start) infinite",
      },
    },
  },
  plugins: [],
};

export default config;
