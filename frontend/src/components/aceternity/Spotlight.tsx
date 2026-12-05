import { motion } from 'motion/react'

type SpotlightProps = {
  duration?: number
  xOffset?: number
}

/** Aceternity Spotlight (toned down for performance & focus). */
export function Spotlight({ duration = 10, xOffset = 80 }: SpotlightProps) {
  const g1 =
    'radial-gradient(68.54% 68.72% at 55.02% 31.46%, hsla(187, 90%, 55%, .09) 0, hsla(210, 40%, 30%, .02) 55%, transparent 80%)'
  const g2 =
    'radial-gradient(50% 50% at 50% 50%, hsla(187, 85%, 60%, .05) 0, transparent 85%)'

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 1.2 }}
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
      aria-hidden
    >
      <motion.div
        animate={{ x: [0, xOffset, 0] }}
        transition={{ duration, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
        className="absolute -top-40 left-0 h-[80vh] w-[min(100vw,720px)]"
        style={{ background: g1 }}
      />
      <motion.div
        animate={{ x: [0, -xOffset, 0] }}
        transition={{ duration: duration * 1.1, repeat: Infinity, repeatType: 'reverse', ease: 'easeInOut' }}
        className="absolute -top-32 right-0 h-[70vh] w-[min(80vw,520px)]"
        style={{ background: g2 }}
      />
    </motion.div>
  )
}