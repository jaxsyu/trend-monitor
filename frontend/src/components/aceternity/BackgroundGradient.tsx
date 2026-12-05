import { cn } from '../../lib/utils'
import { motion } from 'motion/react'
import type { ReactNode } from 'react'

type Props = {
  children: ReactNode
  className?: string
  containerClassName?: string
  animate?: boolean
}

/** Aceternity BackgroundGradient — cyan/violet palette, subtle motion. */
export function BackgroundGradient({
  children,
  className,
  containerClassName,
  animate = true,
}: Props) {
  const variants = {
    initial: { backgroundPosition: '0% 50%' },
    animate: { backgroundPosition: ['0% 50%', '100% 50%', '0% 50%'] },
  }

  const gradient =
    'bg-[radial-gradient(circle_at_0%_100%,#0ea5e9_0%,transparent_45%),radial-gradient(circle_at_100%_0%,#6366f1_0%,transparent_40%),radial-gradient(circle_at_100%_100%,#22d3ee_0%,transparent_50%)]'

  return (
    <div className={cn('relative p-[1px] group rounded-2xl', containerClassName)}>
      <motion.div
        variants={animate ? variants : undefined}
        initial={animate ? 'initial' : undefined}
        animate={animate ? 'animate' : undefined}
        transition={animate ? { duration: 8, repeat: Infinity, repeatType: 'reverse' } : undefined}
        style={{ backgroundSize: animate ? '200% 200%' : undefined }}
        className={cn('absolute inset-0 rounded-2xl opacity-40 blur-md', gradient)}
      />
      <motion.div
        variants={animate ? variants : undefined}
        initial={animate ? 'initial' : undefined}
        animate={animate ? 'animate' : undefined}
        transition={animate ? { duration: 8, repeat: Infinity, repeatType: 'reverse' } : undefined}
        style={{ backgroundSize: animate ? '200% 200%' : undefined }}
        className={cn('absolute inset-0 rounded-2xl opacity-70', gradient)}
      />
      <div className={cn('relative z-10 rounded-2xl', className)}>{children}</div>
    </div>
  )
}