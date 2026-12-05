import {
  motion,
  useAnimationFrame,
  useMotionTemplate,
  useMotionValue,
  useTransform,
} from 'motion/react'
import { useRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { cn } from '../../lib/utils'

function MovingBorder({
  children,
  duration = 2800,
  rx = '30%',
  ry = '30%',
}: {
  children: ReactNode
  duration?: number
  rx?: string
  ry?: string
}) {
  const pathRef = useRef<SVGRectElement>(null)
  const progress = useMotionValue(0)

  useAnimationFrame((time: number) => {
    const length = pathRef.current?.getTotalLength()
    if (length) {
      const pxPerMillisecond = length / duration
      progress.set((time * pxPerMillisecond) % length)
    }
  })

  const x = useTransform(progress, (val: number) => pathRef.current?.getPointAtLength(val).x ?? 0)
  const y = useTransform(progress, (val: number) => pathRef.current?.getPointAtLength(val).y ?? 0)
  const transform = useMotionTemplate`translateX(${x}px) translateY(${y}px) translateX(-50%) translateY(-50%)`

  return (
    <>
      <svg
        xmlns="http://www.w3.org/2000/svg"
        preserveAspectRatio="none"
        className="absolute h-full w-full"
        width="100%"
        height="100%"
        aria-hidden
      >
        <rect fill="none" width="100%" height="100%" rx={rx} ry={ry} ref={pathRef} />
      </svg>
      <motion.div style={{ position: 'absolute', top: 0, left: 0, display: 'inline-block', transform }}>
        {children}
      </motion.div>
    </>
  )
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  containerClassName?: string
  borderClassName?: string
  duration?: number
}

/** Aceternity Moving Border button — primary CTA. */
export function MovingBorderButton({
  children,
  className,
  containerClassName,
  borderClassName,
  duration,
  ...props
}: Props) {
  const borderRadius = '0.875rem'

  return (
    <button
      type="button"
      className={cn('relative overflow-hidden bg-transparent p-[1px] w-full', containerClassName)}
      style={{ borderRadius }}
      {...props}
    >
      <div className="absolute inset-0" style={{ borderRadius: `calc(${borderRadius} * 0.96)` }}>
        <MovingBorder duration={duration} rx="30%" ry="30%">
          <div
            className={cn(
              'h-16 w-16 bg-[radial-gradient(#22d3ee_35%,transparent_65%)] opacity-90',
              borderClassName,
            )}
          />
        </MovingBorder>
      </div>
      <div
        className={cn(
          'relative flex h-full w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-neutral-950/90 px-4 py-2.5 text-sm font-medium text-cyan-50 backdrop-blur-md transition-colors hover:bg-neutral-900/95 disabled:opacity-50',
          className,
        )}
        style={{ borderRadius: `calc(${borderRadius} * 0.96)` }}
      >
        {children}
      </div>
    </button>
  )
}