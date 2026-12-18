import type { HTMLAttributes, ReactNode } from 'react'

/** Large, quiet surface: no border, generous radius and padding. */
export function Card({ className = '', children, ...rest }: HTMLAttributes<HTMLElement> & { children: ReactNode }) {
  return (
    <section className={`min-w-0 rounded-[28px] bg-surface p-5 sm:p-8 ${className}`} {...rest}>
      {children}
    </section>
  )
}

export function CardTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">{children}</h2>
      {aside}
    </div>
  )
}
