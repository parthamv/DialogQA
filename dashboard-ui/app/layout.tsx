import './globals.css'
import type { Metadata } from 'next'
import BackgroundFX from '../components/BackgroundFX'
import Logo from '../components/Logo'
import { Space_Grotesk, Roboto_Mono } from 'next/font/google'

const grotesk = Space_Grotesk({ subsets: ['latin'], variable: '--font-grotesk' })
const mono = Roboto_Mono({ subsets: ['latin'], variable: '--font-mono' })

export const metadata: Metadata = {
  title: 'Synth DiLog QA • Dashboard',
  description: 'Black-box dialogue evaluation',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`min-h-screen text-text bg-bg ${grotesk.variable} ${mono.variable}`}>
        <BackgroundFX />
        <div className="max-w-7xl mx-auto p-8 relative">
          <div className="flex items-center justify-between">
            <Logo />
            <div className="text-sm text-muted"></div>
          </div>
          <div className="mt-1 h-px bg-gradient-to-r from-transparent via-border to-transparent" />
          <div className="mt-6">{children}</div>
        </div>
      </body>
    </html>
  )
} 