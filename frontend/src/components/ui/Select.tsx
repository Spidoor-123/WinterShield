import type { SelectHTMLAttributes } from 'react'

export function Select({
  label,
  options,
  className = '',
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; options: { value: string; label: string }[] }) {
  return (
    <label className={`flex flex-col gap-1.5 text-xs font-medium text-muted ${className}`}>
      {label}
      <select
        className="rounded-xl border border-white/10 bg-night-2 px-3.5 py-2.5 text-[15px] text-ink transition-colors focus:border-ice focus:outline-none"
        {...rest}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  )
}
