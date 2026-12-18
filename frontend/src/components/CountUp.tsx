import { useEffect, useState } from 'react'

type CountUpProps = {
  value: string | number
  suffix?: string
  durationMs?: number
}

export function CountUp({ value, suffix = '', durationMs = 620 }: CountUpProps) {
  const numeric = typeof value === 'number' ? value : Number(value)
  const isNumber = Number.isFinite(numeric) && String(value).trim() !== '' && value !== '—'
  const [display, setDisplay] = useState<number>(isNumber ? 0 : 0)

  useEffect(() => {
    if (!isNumber) return
    let rafId = 0
    const start = performance.now()
    const hasDecimal = !Number.isInteger(numeric)

    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / durationMs)
      const eased = 1 - Math.pow(1 - progress, 3)
      const current = numeric * eased
      setDisplay(hasDecimal ? Math.round(current * 10) / 10 : Math.round(current))
      if (progress < 1) {
        rafId = requestAnimationFrame(tick)
      } else {
        setDisplay(numeric)
      }
    }
    rafId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafId)
  }, [numeric, isNumber, durationMs])

  if (!isNumber) return <>{value}</>
  return (
    <>
      {display}
      {suffix}
    </>
  )
}
