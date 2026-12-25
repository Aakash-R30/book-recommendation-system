/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: {
          50: "#FBF9F5",
          100: "#F5F1E8",
          200: "#EAE3D3",
          300: "#DDD2BC",
        },
        ink: {
          950: "#141522",
          900: "#1D1F33",
          700: "#3E4158",
          500: "#63677E",
          400: "#8A8EA3",
        },
        coral: {
          500: "#E05A47",
          600: "#C94735",
        },
      },
      fontFamily: {
        serif: ["Newsreader", "Georgia", "serif"],
        sans: ["Plus Jakarta Sans", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      boxShadow: {
        editorial: "0 10px 30px -10px rgba(20, 21, 34, 0.08), 0 4px 10px -4px rgba(20, 21, 34, 0.04)",
        book: "0 14px 28px -8px rgba(20, 21, 34, 0.22), 0 4px 8px -2px rgba(20, 21, 34, 0.12)",
      },
    },
  },
  plugins: [],
};
