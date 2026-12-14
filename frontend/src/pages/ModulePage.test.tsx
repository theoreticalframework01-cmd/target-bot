import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ModulePage } from './ModulePage'

describe('ModulePage', () => {
  it('renders the Uzbek module heading and loading state', () => {
    const markup = renderToStaticMarkup(
      <ModulePage
        title="Arizalar"
        description="Ruxsat berilgan arizalar ro'yxati."
        endpoint="/api/applications/"
        columns={[{ key: 'id', label: 'ID' }]}
      />,
    )

    expect(markup).toContain('Arizalar')
    expect(markup).toContain('Ma&#x27;lumotlar yuklanmoqda...')
  })
})
