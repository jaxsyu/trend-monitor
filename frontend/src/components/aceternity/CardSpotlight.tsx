import { motion, useMotionTemplate, useMotionValue } from 'motion/react'
import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/utils'

type Props = HTMLAttributes<HTMLDivElement> & {
  children: ReactNode
  radius?: number
}

/** Lightweight Aceternity-style card spotlight (no WebGL canvas). */
export function CardSpotlight({ children, className, radius = 280, ...props }: Props) {
  const mouseX = useMotionValue(0)
  const mouseY = useMotionValue(0)
  const spotlightBg = useMotionTemplate`radial-gradient(${radius}px circle at ${mouseX}px ${mouseY}px, rgba(34,211,238,0.12), transparent 75%)`

  return (
    <div
      className={cn(
        'group/spotlight relative rounded-xl border border-white/[0.08] bg-neutral-950/60 backdrop-blur-sm',
        className,
      )}
      onMouseMove={(e) => {
        const { left, top } = e.currentTarget.getBoundingClientRect()
        mouseX.set(e.clientX - left)
        mouseY.set(e.clientY - top)
      }}
      {...props}
    >
      <motion.div
        className="pointer-events-none absolute -inset-px rounded-xl opacity-0 transition-opacity duration-300 group-hover/spotlight:opacity-100"
        style={{ background: spotlightBg }}
      />
      <div className="relative z-10">{children}</div>
    </div>
  )
}