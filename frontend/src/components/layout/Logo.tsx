export function Logo({ className = 'h-7 w-7' }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <path
        d="M32 4 8 13v17c0 15 10 26 24 30 14-4 24-15 24-30V13L32 4z"
        fill="#0b1220"
        stroke="#7dd3fc"
        strokeWidth="3"
      />
      <g stroke="#7dd3fc" strokeWidth="3" strokeLinecap="round" fill="none">
        <path d="M32 18v24M21.6 24l20.8 12M21.6 36l20.8-12" />
        <path d="M28 20l4 3 4-3M28 40l4-3 4 3" />
      </g>
    </svg>
  )
}
