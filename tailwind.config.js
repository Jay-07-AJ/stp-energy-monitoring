export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        navy: "#102A43",
        ink: "#101C2C",
        teal: "#087E83",
        cyan: "#21B6C7",
        canvas: "#F3F7FA",
        ok: "#16A36A",
        warn: "#E6A23C",
        crit: "#D64545",
      },
      fontFamily: {
        sans: ["IBM Plex Sans", "Segoe UI", "sans-serif"],
        mono: ["IBM Plex Mono", "Consolas", "monospace"],
      },
      boxShadow: {
        card: "0 10px 30px -18px rgba(16, 42, 67, 0.45)",
      },
    },
  },
  plugins: [],
};
