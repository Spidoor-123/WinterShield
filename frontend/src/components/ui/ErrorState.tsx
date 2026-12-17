import { AlertTriangle, RotateCw } from 'lucide-react'
import { Button } from './Button'

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-2xl border border-risk-severe/30 bg-risk-severe/10 p-4 text-sm sm:flex-row sm:items-center sm:justify-between"
    >
      <p className="flex items-start gap-2 text-ink">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-risk-severe" aria-hidden="true" />
        {message}
      </p>
      {onRetry && (
        <Button onClick={onRetry}>
          <RotateCw className="h-4 w-4" aria-hidden="true" /> Try again
        </Button>
      )}
    </div>
  )
}
