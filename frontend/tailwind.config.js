/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // CodeSense Approved Palette
        bg: {
          main: '#0A0D14',       // Main background
          panel: '#121722',      // Panel surfaces
          subtle: '#181F2E',     // Secondary elevated surfaces
          hover: '#1E2638',      // Interactive hover states
        },
        border: {
          subtle: '#1E2638',     // Standard borders and dividers
          focus: '#6366F1',      // Focused borders
          muted: '#171E2E',      // Muted structural borders
        },
        accent: {
          primary: '#6366F1',    // Primary action accent (Indigo)
          hover: '#4F46E5',
          ai: '#8B5CF6',         // AI indicator / provenance (Purple)
          'ai-subtle': '#251E3E',
        },
        status: {
          success: '#10B981',    // Deterministic pass / verified
          'success-bg': '#06281E',
          warning: '#F59E0B',    // Warnings / boundary conditions
          'warning-bg': '#2E1E05',
          error: '#EF4444',      // Syntax errors / test failures
          'error-bg': '#2E0B0B',
          info: '#0EA5E9',       // Runtime info / suggestions
          'info-bg': '#072438',
        },
        text: {
          primary: '#F8FAFC',    // Highest contrast text
          secondary: '#94A3B8',  // Secondary labels / descriptions
          muted: '#64748B',      // Inactive tabs / metadata / shortcuts
          code: '#E2E8F0',       // Monospace code text
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'Fira Code', 'Consolas', 'monospace'],
      },
      boxShadow: {
        'subtle': '0 1px 2px 0 rgba(0, 0, 0, 0.4)',
        'panel': '0 4px 6px -1px rgba(0, 0, 0, 0.5)',
      }
    },
  },
  plugins: [],
}
