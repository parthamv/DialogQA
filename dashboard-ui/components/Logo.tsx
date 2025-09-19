"use client"
import { motion } from "framer-motion"

export default function Logo() {
  return (
    <motion.div
      className="relative select-none"
      initial={{ opacity: 0, y: -6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: "easeOut" }}
    >
      <motion.div
        className="bg-gradient-to-r from-[#7aa2ff] via-[#b57bff] to-[#6fffe9] bg-clip-text text-transparent"
        initial={{ letterSpacing: "0.05em" }}
        animate={{ letterSpacing: ["0.05em", "0.12em", "0.08em"] }}
        transition={{ duration: 4, ease: "easeInOut", repeat: Infinity, repeatType: "mirror" }}
      >
        <span className="block mr-20 mx-auto text-center text-3xl md:text-5xl font-extrabold tracking-wider">
          DialogQA – Synth Evaluator
          
        </span>
      </motion.div>

      {/* Animated underline with sweeping glint */}
      <div className="pointer-events-none relative mt-1 h-[6px]">
        {/* base subtle line */}
        <div className="absolute inset-x-0 top-2 h-px bg-gradient-to-r from-transparent via-[#2a2f45] to-transparent" />
        {/* moving glint (wider and longer travel) */}
        <motion.div
          className="absolute top-1 h-[3px] w-40 md:w-64 rounded bg-gradient-to-r from-transparent via-[#7aa2ff] to-transparent blur-[1px]"
          initial={{ x: "-25%", opacity: 1 }}
          animate={{ x: ["-25%", "200%", "-25%"], opacity: [1, 1, 1] }}
          transition={{ duration: 2.6, ease: "easeInOut", repeat: Infinity }}
        />
        {/* soft glow */}
        <div className="absolute inset-x-0 top-2 h-px blur-[3px] bg-gradient-to-r from-transparent via-[#7aa2ff]/40 to-transparent" />
      </div>
    </motion.div>
  )
} 