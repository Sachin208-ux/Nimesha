import { useCallback, useEffect, useRef, useState } from 'react'

/** Minimal data-fetching hook: { data, error, loading, reload }. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const alive = useRef(true)

  const load = useCallback(() => {
    setLoading(true)
    setError(null)
    fn()
      .then((d) => { if (alive.current) setData(d) })
      .catch((e: Error) => { if (alive.current) setError(e.message) })
      .finally(() => { if (alive.current) setLoading(false) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    alive.current = true
    load()
    return () => { alive.current = false }
  }, [load])

  return { data, error, loading, reload: load, setData }
}
