import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ApplicationReviewBadge } from './ApplicationReviewBadge'
import { ApplicationReviewActions } from './ApplicationReviewActions'

describe('ApplicationReviewBadge', () => {
  it('renders the four review states in Uzbek Latin', () => {
    expect(
      renderToStaticMarkup(<ApplicationReviewBadge status="new" />),
    ).toContain('Yangi')
    expect(
      renderToStaticMarkup(<ApplicationReviewBadge status="reviewed" />),
    ).toContain('Ko‘rib chiqildi')
    expect(
      renderToStaticMarkup(<ApplicationReviewBadge status="deferred" />),
    ).toContain('Keyinroq')
    expect(
      renderToStaticMarkup(<ApplicationReviewBadge status="not_reviewed" />),
    ).toContain('Ko‘rib chiqilmadi')
  })

  it('disables review actions while a request is processing', () => {
    const markup = renderToStaticMarkup(
      <ApplicationReviewActions
        status="new"
        busy
        onAction={() => undefined}
      />,
    )
    expect(markup).toContain('disabled')
    expect(markup).toContain('Bajarilmoqda...')
    expect(markup).not.toContain('Ko‘rib chiqildi')

    const idleMarkup = renderToStaticMarkup(
      <ApplicationReviewActions
        status="new"
        busy={false}
        onAction={() => undefined}
      />,
    )
    expect(idleMarkup).toContain('Ko‘rib chiqildi')
    expect(idleMarkup).toContain('Keyinroqqa qoldirish')
  })
})
