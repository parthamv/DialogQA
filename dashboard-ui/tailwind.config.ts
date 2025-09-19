import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './app/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: '#0b0b0f',
        panel: '#13131a',
        panel2: '#171722',
        muted: '#9aa0aa',
        text: '#e6e8eb',
        accent: '#5b8cff',
        accent2: '#24d1b5',
        border: '#222433',
      },
      boxShadow: {
        panel: '0 10px 30px rgba(0,0,0,.35)'
      }
    },
  },
  plugins: [],
}
export default config 