import { useEffect, useState } from 'react'
import { Download, RefreshCw, Share, Smartphone, X } from 'lucide-react'
import { useLanguage } from '../i18n'

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export function InstallAppButton() {
  const { t } = useLanguage()
  const [deferredPrompt, setDeferredPrompt] =
    useState<BeforeInstallPromptEvent | null>(null)
  const [isInstalled, setIsInstalled] = useState(false)
  const [guideOpen, setGuideOpen] = useState(false)
  const [updating, setUpdating] = useState(false)

  useEffect(() => {
    const standalone =
      window.matchMedia?.('(display-mode: standalone)').matches ||
      (window.navigator as Navigator & { standalone?: boolean }).standalone === true
    if (standalone) {
      setIsInstalled(true)
      return
    }

    const handleBeforeInstall = (event: Event) => {
      event.preventDefault()
      setDeferredPrompt(event as BeforeInstallPromptEvent)
    }

    const handleInstalled = () => {
      setIsInstalled(true)
      setDeferredPrompt(null)
      setGuideOpen(false)
    }

    window.addEventListener('beforeinstallprompt', handleBeforeInstall)
    window.addEventListener('appinstalled', handleInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstall)
      window.removeEventListener('appinstalled', handleInstalled)
    }
  }, [])

  const handleInstallClick = async () => {
    if (deferredPrompt) {
      await deferredPrompt.prompt()
      const choice = await deferredPrompt.userChoice
      if (choice.outcome === 'accepted') {
        setIsInstalled(true)
      }
      setDeferredPrompt(null)
      return
    }
    setGuideOpen(true)
  }

  const handleRefreshApp = async () => {
    setUpdating(true)
    try {
      if ('caches' in window) {
        const keys = await window.caches.keys()
        await Promise.all(keys.map((key) => window.caches.delete(key)))
      }
      if ('serviceWorker' in navigator) {
        const regs = await navigator.serviceWorker.getRegistrations()
        await Promise.all(regs.map((reg) => reg.update().catch(() => undefined)))
      }
    } finally {
      window.location.reload()
    }
  }

  return (
    <>
      <div className="sidebar__action-pair">
        <button
          type="button"
          className="sidebar__refresh-btn"
          onClick={() => void handleRefreshApp()}
          disabled={updating}
        >
          <RefreshCw size={15} className={updating ? 'spin-icon' : ''} />
          <span>{updating ? t('btn_refreshing') : t('btn_refresh')}</span>
        </button>

        {!isInstalled && (
          <button
            type="button"
            className="sidebar__install-btn"
            onClick={() => void handleInstallClick()}
          >
            <Download size={15} />
            <span>{t('btn_install')}</span>
          </button>
        )}
      </div>

      {guideOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          onClick={() => setGuideOpen(false)}
        >
          <div
            className="modal-card modal-card--3d install-guide-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="install-guide-modal__head">
              <div className="entity-card-3d__icon">
                <Smartphone size={20} />
              </div>
              <div>
                <h2>Target HR ilovasini o'rnatish</h2>
                <p>Telefon yoki kompyuteringiz ekraniga 10 soniyada o'rnating</p>
              </div>
              <button
                type="button"
                className="install-guide-modal__close"
                onClick={() => setGuideOpen(false)}
                aria-label="Yopish"
              >
                <X size={18} />
              </button>
            </div>

            <div className="install-guide-steps">
              <div className="install-guide-step">
                <strong>iPhone / iPad (Safari):</strong>
                <p>
                  1. Ekranning pastidagi <Share size={13} /> <b>Ulashish (Share)</b> tugmasini bosing.
                  <br />
                  2. <b>Add to Home Screen (Bosh ekranga qo'shish)</b> → <b>Add</b> ni bosing.
                </p>
              </div>

              <div className="install-guide-step">
                <strong>Android (Chrome):</strong>
                <p>
                  1. Yuqori o'ng burchakdagi <b>⋮</b> menyuni bosing.
                  <br />
                  2. <b>Install app</b> yoki <b>Install and create shortcut</b> ni tanlang.
                </p>
              </div>

              <div className="install-guide-step">
                <strong>Kompyuter (Chrome / Edge):</strong>
                <p>
                  Manzil satrining o'ng chetidagi <b>O'rnatish (Install)</b> belgisini bosing.
                </p>
              </div>
            </div>

            <div className="modal-actions">
              <button
                type="button"
                className="btn-3d-primary"
                onClick={() => setGuideOpen(false)}
              >
                Tushunarli
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
