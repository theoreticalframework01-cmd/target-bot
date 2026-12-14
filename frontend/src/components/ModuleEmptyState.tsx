import { DatabaseZap } from 'lucide-react'

type ModuleEmptyStateProps = {
  title: string
  description: string
}

export function ModuleEmptyState({ title, description }: ModuleEmptyStateProps) {
  return (
    <section className="module-empty">
      <div className="module-empty__icon">
        <DatabaseZap size={34} />
      </div>
      <h1>{title}</h1>
      <p>{description}</p>
    </section>
  )
}
