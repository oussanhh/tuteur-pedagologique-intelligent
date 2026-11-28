import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0B0B0C',
          800: '#141416',
          700: '#202023',
        },
        violet: {
          50: '#171a0d',
          100: '#242916',
          200: '#394021',
          300: '#59652d',
          400: '#8cae2a',
          500: '#C6F432',
          600: '#C6F432',
          700: '#a5cf22',
          800: '#829f1d',
          900: '#627817',
          DEFAULT: '#C6F432',
          light: '#d5fb58',
        },
        cyan: {
          50: '#171a0d',
          100: '#242916',
          200: '#394021',
          300: '#59652d',
          400: '#8cae2a',
          500: '#C6F432',
          600: '#C6F432',
          700: '#a5cf22',
          800: '#829f1d',
          900: '#627817',
          DEFAULT: '#C6F432',
          light: '#d5fb58',
        },
        slate: {
          50: '#101012',
          100: '#171719',
          200: '#27272a',
          300: '#3f3f43',
          400: '#8b8b91',
          500: '#a1a1a8',
          600: '#c4c4c8',
          700: '#e2e2e5',
          800: '#f2f2f3',
          900: '#FFFFFF',
          950: '#0B0B0C',
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
      },
      borderRadius: {
        '2xl': '1rem',
        '3xl': '1.5rem',
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-out',
        'pulse-soft': 'pulseSoft 1.5s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        pulseSoft: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.5' },
        },
      },
    },
  },
  plugins: [],
};

export default config;
