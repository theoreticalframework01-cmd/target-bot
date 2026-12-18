import { useRef, type MouseEvent, type ReactNode } from 'react'

type Tilt3DProps = {
  children: ReactNode
  className?: string
  maxTilt?: number
}

export function Tilt3D({ children, className = '', maxTilt = 9 }: Tilt3DProps) {
  const ref = useRef<HTMLDivElement>(null)

  const handleMouseMove = (event: MouseEvent<HTMLDivElement>) => {
    const el = ref.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const x = (event.clientX - rect.left) / rect.width
    const y = (event.clientY - rect.top) / rect.height
    const rotateY = (x - 0.5) * maxTilt * 2
    const rotateX = (0.5 - y) * maxTilt * 2
    el.style.transform = `perspective(900px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) translateY(-5px) scale3d(1.015, 1.015, 1.015)`
    el.style.setProperty('--glare-x', `${(x * 100).toFixed(1)}%`)
    el.style.setProperty('--glare-y', `${(y * 100).toFixed(1)}%`)
    el.style.setProperty('--glare-opacity', '1')
  }

  const handleMouseLeave = () => {
    const el = ref.current
    if (!el) return
    el.style.transform =
      'perspective(900px) rotateX(0deg) rotateY(0deg) translateY(0px) scale3d(1, 1, 1)'
    el.style.setProperty('--glare-opacity', '0')
  }

  return (
    <div
      ref={ref}
      className={`tilt-3d ${className}`}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      <div className="tilt-3d__glare" aria-hidden="true" />
      {children}
    </div>
  )
}
