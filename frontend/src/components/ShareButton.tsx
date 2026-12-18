import { Share2 } from 'lucide-react'
import { type RefObject, useState } from 'react'
import { Button } from './ui/Button'

/** Renders `target` to a PNG and opens the share sheet (phones) or downloads it (desktop). */
export function ShareButton({
  target,
  fileName,
  title,
}: {
  target: RefObject<HTMLElement | null>
  fileName: string
  title: string
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const share = async () => {
    if (!target.current) return
    setBusy(true)
    setError(null)
    try {
      const { toBlob } = await import('html-to-image') // only loaded when someone shares
      const blob = await toBlob(target.current, {
        backgroundColor: '#000000',
        pixelRatio: 2,
        cacheBust: true,
        style: { margin: '0' },
      })
      if (!blob) throw new Error('empty image')
      const file = new File([blob], fileName, { type: 'image/png' })
      if (navigator.canShare?.({ files: [file] })) {
        await navigator.share({ files: [file], title, text: `${title} — WinterShield` })
      } else {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = fileName
        a.click()
        setTimeout(() => URL.revokeObjectURL(url), 1000)
      }
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) setError('Could not create the image.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <span className="inline-flex items-center gap-2">
      <Button onClick={share} disabled={busy}>
        <Share2 className="h-4 w-4" aria-hidden="true" /> {busy ? 'Preparing…' : 'Share as image'}
      </Button>
      {error && (
        <span role="alert" className="text-xs text-risk-severe">
          {error}
        </span>
      )}
    </span>
  )
}
