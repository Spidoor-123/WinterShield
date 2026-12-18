import type { ReactNode } from 'react'

/** Large page title in the product-page style: eyebrow, headline, one calm sentence. */
export function PageHeader({ eyebrow, title, children }: { eyebrow: string; title: ReactNode; children?: ReactNode }) {
  return (
    <header className="pb-2 pt-6 sm:pt-10">
      <p className="text-sm font-semibold text-ice">{eyebrow}</p>
      <h1 className="font-display mt-2 text-4xl font-semibold leading-[1.05] text-ink sm:text-6xl">{title}</h1>
      {children && <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted sm:text-xl">{children}</p>}
    </header>
  )
}
