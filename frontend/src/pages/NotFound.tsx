import { Link } from 'react-router'

export default function NotFound() {
  return (
    <section className="py-16 text-center">
      <h1 className="font-display text-3xl font-semibold">Page not found</h1>
      <p className="mt-2 text-muted">That page got lost in the fog.</p>
      <Link to="/" className="mt-6 inline-block rounded-lg bg-ice px-4 py-2 font-medium text-night">
        Back to today's brief
      </Link>
    </section>
  )
}
