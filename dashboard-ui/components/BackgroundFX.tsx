"use client"

import { motion } from "framer-motion"

export default function BackgroundFX() {
  const stars = Array.from({ length: 18 }).map((_, i) => ({
    key: i,
    top: `${Math.random() * 100}%`,
    left: `${Math.random() * 100}%`,
    delay: Math.random() * 8,
    duration: 2 + Math.random() * 3,
  }))

  const bubbles = Array.from({ length: 10 }).map((_, i) => ({
    key: i,
    top: `${10 + Math.random() * 70}%`,
    left: `${Math.random() * 80}%`,
    w: 140 + Math.round(Math.random() * 120),
    h: 44 + Math.round(Math.random() * 28),
    delay: Math.random() * 6,
    duration: 12 + Math.random() * 10,
  }))

  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      {/* Subtle animated grid (slightly stronger) */}
      <div className="absolute inset-0 opacity-[0.18] [background-image:linear-gradient(transparent_23px,#12131b_24px),linear-gradient(90deg,transparent_23px,#12131b_24px)] [background-size:24px_24px] [mask-image:radial-gradient(ellipse_at_center,black,transparent_80%)]" />

      {/* Glow orbs */}
      <motion.div
        className="absolute -top-40 -left-40 h-[40rem] w-[40rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(36,209,181,0.36),transparent_60%)] blur-3xl"
        animate={{ x: [0, 80, -40, 0], y: [0, 60, -30, 0], rotate: [0, 20, -10, 0] }}
        transition={{ duration: 25, repeat: Infinity, ease: "linear" }}
      />
      <motion.div
        className="absolute -bottom-48 -right-24 h-[45rem] w-[45rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(91,140,255,0.34),transparent_60%)] blur-3xl"
        animate={{ x: [0, -50, 30, 0], y: [0, -70, 40, 0], rotate: [0, -15, 10, 0] }}
        transition={{ duration: 28, repeat: Infinity, ease: "linear", delay: 2 }}
      />
      <motion.div
        className="absolute top-1/3 left-1/2 h-[25rem] w-[25rem] -translate-x-1/2 rounded-full bg-[radial-gradient(circle_at_center,rgba(120,80,255,0.24),transparent_60%)] blur-2xl"
        animate={{ scale: [1, 1.1, 0.95, 1], rotate: [0, 10, -8, 0] }}
        transition={{ duration: 22, repeat: Infinity, ease: "easeInOut", delay: 1 }}
      />

      {/* Shooting stars */}
      {stars.map((s) => (
        <motion.div
          key={s.key}
          className="absolute h-px w-24 bg-gradient-to-r from-transparent via-[#7aa2ff] to-transparent"
          style={{ top: s.top, left: s.left }}
          initial={{ opacity: 0, x: -100 }}
          animate={{ opacity: [0, 1, 0], x: [-100, 220, 340] }}
          transition={{ duration: s.duration, delay: s.delay, repeat: Infinity, repeatDelay: 2.5 }}
        />
      ))}

      {/* Drifting chat bubbles */}
      {bubbles.map((b) => (
        <motion.div
          key={b.key}
          className="absolute rounded-2xl border border-[#1f2333] bg-[#0f1018]/80 shadow-[0_0_28px_rgba(122,162,255,0.18)]"
          style={{ top: b.top, left: b.left, width: b.w, height: b.h }}
          initial={{ y: 0, opacity: 0.0 }}
          animate={{ y: [-14, 14, -12, 0], opacity: [0.0, 0.5, 0.36, 0.5] }}
          transition={{ duration: b.duration, delay: b.delay, repeat: Infinity, ease: "easeInOut" }}
        >
          <div className="absolute -bottom-2 left-6 h-4 w-4 rotate-45 border-l border-b border-[#1f2333] bg-[#0f1018]/80" />
          <div className="px-3 py-2 text-[10px] uppercase tracking-widest text-[#9aa2c2]">chat</div>
        </motion.div>
      ))}

      {/* Subtle chatbot mascot (SVG) */}
      <motion.svg
        className="absolute bottom-8 right-8 h-[220px] w-[220px] opacity-[0.22]"
        viewBox="0 0 200 200"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        initial={{ y: 0, rotate: 0 }}
        animate={{ y: [-6, 4, -3, 0], rotate: [0, 2, -1, 0] }}
        transition={{ duration: 14, repeat: Infinity, ease: "easeInOut" }}
      >
        <defs>
          <linearGradient id="g1" x1="0" x2="1" y1="0" y2="1">
            <stop offset="0%" stopColor="#7aa2ff" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#6fffe9" stopOpacity="0.9" />
          </linearGradient>
        </defs>
        <rect x="30" y="50" rx="26" ry="26" width="140" height="110" stroke="url(#g1)" strokeWidth="2" fill="#0e0f15" />
        <rect x="60" y="85" rx="10" ry="10" width="24" height="24" fill="#7aa2ff" />
        <rect x="116" y="85" rx="10" ry="10" width="24" height="24" fill="#24d1b5" />
        <rect x="70" y="130" rx="6" ry="6" width="60" height="10" fill="#1b1f2d" />
        <circle cx="100" cy="42" r="8" fill="#0e0f15" stroke="url(#g1)" strokeWidth="2" />
        <line x1="100" y1="50" x2="100" y2="60" stroke="#2a2f45" strokeWidth="2" />
      </motion.svg>
    </div>
  )
} 