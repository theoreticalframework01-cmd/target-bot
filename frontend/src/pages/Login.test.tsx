import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Login } from './Login'

describe('Login', () => {
  it('renders the optional Remember me control', () => {
    const markup = renderToStaticMarkup(<Login onLogin={() => undefined} />)

    expect(markup).toContain('Meni eslab qol')
    expect(markup).toContain('type="checkbox"')
  })
})
