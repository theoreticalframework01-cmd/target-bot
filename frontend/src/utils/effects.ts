/** Subtle tactile vibration on supported Android / mobile browsers. */
export function triggerHaptic(pattern: number | number[] = 12): void {
  try {
    if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
      navigator.vibrate(pattern)
    }
  } catch {
    // ignore unsupported environments
  }
}

/** Lightweight zero-dependency celebratory confetti burst (1.7s). */
export function launchConfetti(): void {
  try {
    if (typeof document === 'undefined' || typeof window === 'undefined') return
    const canvas = document.createElement('canvas')
    canvas.style.position = 'fixed'
    canvas.style.inset = '0'
    canvas.style.width = '100vw'
    canvas.style.height = '100vh'
    canvas.style.pointerEvents = 'none'
    canvas.style.zIndex = '99999'
    canvas.width = window.innerWidth
    canvas.height = window.innerHeight
    document.body.appendChild(canvas)

    const ctx = canvas.getContext('2d')
    if (!ctx) {
      canvas.remove()
      return
    }

    const colors = ['#ec2d37', '#f59e0b', '#22c55e', '#3b82f6', '#ffffff', '#d4a234']
    const particles = Array.from({ length: 72 }, () => {
      const angle = (Math.random() * Math.PI * 2)
      const speed = 4 + Math.random() * 9
      return {
        x: canvas.width * (0.3 + Math.random() * 0.4),
        y: canvas.height * 0.32,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 5,
        size: 5 + Math.random() * 6,
        color: colors[Math.floor(Math.random() * colors.length)],
        rotation: Math.random() * 360,
        vr: (Math.random() - 0.5) * 12,
        alpha: 1,
      }
    })

    const start = performance.now()
    const duration = 1700

    const frame = (now: number) => {
      const elapsed = now - start
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      for (const p of particles) {
        p.x += p.vx
        p.y += p.vy
        p.vy += 0.28
        p.vx *= 0.99
        p.rotation += p.vr
        p.alpha = Math.max(0, 1 - elapsed / duration)

        ctx.save()
        ctx.globalAlpha = p.alpha
        ctx.translate(p.x, p.y)
        ctx.rotate((p.rotation * Math.PI) / 180)
        ctx.fillStyle = p.color
        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6)
        ctx.restore()
      }
      if (elapsed < duration) {
        requestAnimationFrame(frame)
      } else {
        canvas.remove()
      }
    }
    requestAnimationFrame(frame)
  } catch {
    // ignore in test environments without canvas
  }
}
