import type { SelectHTMLAttributes } from 'react'

export function Select({
  label,
  options,
  className = '',
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; options: { value: string; label: string }[] }) {
  return (
    <label className={`flex flex-col gap-1 text-xs font-medium text-muted ${className}`}>
      {label}
      <select
        className="rounded-xl border border-white/15 bg-night-2 px-3 py-2 text-sm text-ink focus:border-ice focus:outline-none"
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
