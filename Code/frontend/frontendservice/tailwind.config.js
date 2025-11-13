/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
          'chatgpt': {
            // Primary brand color (used everywhere: buttons, headers, footers)
            'accent': '#e33830',
            
            // Secondary color (used for links, secondary buttons)
            'secondary': '#2892e2',
            
            // Backgrounds
            'bg': '#ffffff',           // Main background
            'bg-light': '#f7f7f7',     // Light gray sections
            'bg-dark': '#e33830',      // Header/footer red background
            
            // Text colors
            'text': '#1a1a1a',         // Primary dark text
            'text-secondary': '#6c757d', // Secondary gray text
            'text-light': '#ffffff',   // White text (on red bg)
            
            // Borders
            'border': '#e0e0e0',       // Subtle border (inferred from common practice)
            
            // Surfaces (cards, etc.)
            'surface': '#ffffff',
          }
        },
      animation: {
        'pulse-slow': 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      }
    },
  },
  plugins: [],
}

