/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  darkMode: ['class'],
  theme: {
    extend: {
      colors: {
        // Design-token style colors (for classes like border-border, bg-background, etc.)
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',

        // Primary using both tokens + your old scale
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
          50: '#eff6ff',
          500: '#3A6FC9',
          600: '#2D5AA3',
          700: '#1F457D',
        },

        // Keep your existing semantic colors
        dark: '#010102',

        success: {
          DEFAULT: '#45C467',
          50: '#f0fdf4',
          500: '#45C467',
          600: '#36A052',
        },
        warning: {
          DEFAULT: '#f59e0b',
          50: '#fffbeb',
          500: '#f59e0b',
          600: '#d97706',
        },
        error: {
          DEFAULT: '#ef4444',
          50: '#fef2f2',
          500: '#ef4444',
          600: '#dc2626',
        },
      },

      // Optional but nice if you're using --radius in your CSS
      borderRadius: {
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
      },

      backgroundImage: {
        'blue-purple-gradient':
          'linear-gradient(135deg, #3A6FC9 0%, #4D72AF 100%)',
        'green-gradient':
          'linear-gradient(135deg, #45C467 0%, #5DAC45 100%)',
      },
    },
  },
  plugins: [
    require("tailwindcss-animate"),
  ],
}
