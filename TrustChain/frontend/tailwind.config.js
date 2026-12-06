/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0A0A0A",
        panel: "#141414",
        line: "#262626",
        lineHover: "#3A3A3A",
        approve: "#10B981",
        escalate: "#FFB700",
        escalateDeep: "#FF6F00",
        reject: "#EF4444",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
