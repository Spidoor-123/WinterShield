import type { ButtonHTMLAttributes } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost'

const STYLES: Record<Variant, string> = {
  primary: 'bg-ice text-night hover:bg-sky-200 disabled:bg-ice/40',
  secondary: 'border border-white/15 bg-white/5 text-ink hover:bg-white/10 disabled:opacity-50',
  ghost: 'text-muted hover:bg-white/5 hover:text-ink disabled:opacity-50',
}

export function Button({
  variant = 'secondary',
  className = '',
  type = 'button',
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed ${STYLES[variant]} ${className}`}
      {...rest}
    />
  )
}
