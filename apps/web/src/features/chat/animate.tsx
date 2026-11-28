import { useEffect, useRef, useState, type ReactNode } from 'react'

const reducedMotion = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true

/** Counts from 0 up to `value` once, on mount. Shows the final value at once under reduced motion. */
export function CountUp({ value, digits = 0, format }: { value: number; digits?: number; format?: (n: number) => string }) {
  const [shown, setShown] = useState(() => (reducedMotion() ? value : 0))
  useEffect(() => {
    if (reducedMotion()) { setShown(value); return }
    const start = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 700)
      setShown(value * (1 - (1 - t) ** 3))
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value])
  return <>{format ? format(shown) : shown.toFixed(digits)}</>
}

/** Reveals `text` a few characters per frame, catching up faster the further behind it is. */
export function useTypewriter(text: string, active: boolean): string {
  const [shown, setShown] = useState(active ? '' : text)
  const target = useRef(text)
  target.current = text
  useEffect(() => {
    if (!active || reducedMotion()) return
    let raf = 0
    const tick = () => {
      setShown((prev) => {
        const t = target.current
        if (!t.startsWith(prev)) return t // answer was replaced (retract/revision): show it whole
        if (prev.length >= t.length) return prev
        return t.slice(0, prev.length + Math.max(1, Math.ceil((t.length - prev.length) / 50)))
      })
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [active])
  if (!active || reducedMotion()) return text
  // Hold back a half-typed "[1" so a citation chip never flashes as raw text.
  return shown.replace(/\[\d{0,2}$/, '')
}

/** False on the first paint, true one frame later, so a width set from it transitions up from 0. */
export function useGrow(): boolean {
  const [grown, setGrown] = useState(reducedMotion())
  useEffect(() => {
    const raf = requestAnimationFrame(() => setGrown(true))
    return () => cancelAnimationFrame(raf)
  }, [])
  return grown
}

export function Typed({ text, active, render }: { text: string; active: boolean; render: (text: string) => ReactNode }) {
  return <>{render(useTypewriter(text, active))}</>
}
