import { Home } from 'lucide-react'
import { Link } from 'react-router-dom'

export function NotFound() {
  return (
    <section className="not-found">
      <span>404</span>
      <h1>Sahifa topilmadi</h1>
      <p>Kiritilgan manzil mavjud emas yoki o‘zgartirilgan.</p>
      <Link to="/">
        <Home size={18} />
        Bosh sahifaga qaytish
      </Link>
    </section>
  )
}
