/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#0F172A', // Slate 900 / dark navy foundation
        surface: {
          DEFAULT: '#1E293B',  // Slate 800
          subtle: '#334155',   // Slate 700
          border: '#475569',   // Slate 600
        },
        text: {
          primary: '#F8FAFC',  // Slate 50
          secondary: '#94A3B8', // Slate 400
          muted: '#64748B',    // Slate 500
        },
        accent: {
          blue: '#38BDF8',     // Sky 400
          emerald: '#34D399',  // Emerald 400
          amber: '#FBBF24',    // Amber 400
          rose: '#F87171',     // Rose 400
        }
      },
      fontFamily: {
        mono: ['Fira Code', 'JetBrains Mono', 'Consolas', 'Courier New', 'monospace'],
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
