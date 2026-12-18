import type { ButtonHTMLAttributes } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost'

const STYLES: Record<Variant, string> = {
  primary: 'bg-action text-white hover:bg-[#3395ff] disabled:bg-action/40 disabled:text-white/60',
  secondary: 'bg-white/[0.08] text-ink hover:bg-white/[0.14] disabled:opacity-40',
  ghost: 'text-ice hover:underline underline-offset-4 disabled:opacity-40',
}

/** Pill buttons. Primary is the single blue call to action; ghost reads as a text link. */
export function Button({
  variant = 'secondary',
  className = '',
  type = 'button',
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-[15px] font-medium transition-colors duration-200 disabled:cursor-not-allowed ${STYLES[variant]} ${className}`}
      {...rest}
    />
  )
}
