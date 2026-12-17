import { useCallback, useState } from 'react'

type State = { status: 'idle' | 'locating' | 'error'; error?: string }

/** Browser geolocation on demand (never on page load — the user clicks "Use my location"). */
export function useGeolocation(onFound: (lat: number, lon: number) => void) {
  const [state, setState] = useState<State>({ status: 'idle' })
  const locate = useCallback(() => {
    if (!('geolocation' in navigator)) {
      setState({ status: 'error', error: 'Location is not available in this browser.' })
      return
    }
    setState({ status: 'locating' })
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setState({ status: 'idle' })
        onFound(pos.coords.latitude, pos.coords.longitude)
      },
      (err) =>
        setState({
          status: 'error',
          error: err.code === err.PERMISSION_DENIED ? 'Location permission was denied.' : 'Could not get your location.',
        }),
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 10 * 60_000 },
    )
  }, [onFound])
  return { ...state, locate }
}
