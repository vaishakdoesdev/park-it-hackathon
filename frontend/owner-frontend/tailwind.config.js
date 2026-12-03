/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: '#12285B',
        midnight: '#0B1633',
        sky: '#B5D8F5',
        mist: '#E6F2FC',
        signal: '#2F6FDE',
        paper: '#FAF9F4',
        soft: '#F1EFE8',
        borderLight: '#E3E0D6',
        textSoft: '#5A6785',
        textFaint: '#9AA4BD',
        darkCard: '#14234A',
        darkSoft: '#1C2E5C',
        darkBorder: '#2A3C6E',
        darkTextSoft: '#A9B6D6',
        darkTextFaint: '#6E7CA3',
        success: {
          DEFAULT: '#2E9E6B',
          fill: '#DDF3E8',
        },
        warning: {
          DEFAULT: '#E3A62A',
          fill: '#FBEFCF',
        },
        error: {
          DEFAULT: '#D64F4A',
          fill: '#F8DAD8',
        },
        booked: {
          DEFAULT: '#8D99B8',
          fill: '#E4E8F2',
        },
        stopped: {
          DEFAULT: '#9AA4BD',
          fill: '#EFEDE6',
        },
        reserved: {
          DEFAULT: '#2F6FDE',
          fill: '#E6F2FC',
        },
      },
      fontFamily: {
        heading: ['Montserrat', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
        sans: ['Inter', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
      },
      borderRadius: {
        card: '16px',
        button: '12px',
        space: '8px',
      },
      boxShadow: {
        panel: '0 12px 32px rgba(11, 22, 51, 0.14)',
      },
      transitionDuration: {
        250: '250ms',
      },
    },
  },
  plugins: [],
}
