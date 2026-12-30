/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{html,ts}'],
  theme: {
    extend: {
      colors: {
        ink: {
          DEFAULT: '#0B0D10',
          panel: '#171B1F',
          raised: '#1C2126',
          card: '#22282E',
          line: '#2A3038',
        },
        accent: {
          blue: '#5B8CFF',
          pink: '#EC4899',
          green: '#34D399',
          amber: '#F59E0B',
          red: '#F87171',
        },
      },
      borderRadius: {
        pill: '9999px',
      },
    },
  },
  plugins: [],
};