import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import SocialButton from '../../ui/SocialButton'
import { useApp } from '../../app/AppState'
import { isLiveApi } from '../../lib/api'

const GIS_SCRIPT_URL = 'https://accounts.google.com/gsi/client'
const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim() || ''

type GoogleAccountsId = {
  initialize: (opts: {
    client_id: string
    callback: (response: { credential?: string }) => void
    auto_select?: boolean
  }) => void
  renderButton: (parent: HTMLElement, options: Record<string, unknown>) => void
  prompt: () => void
}

declare global {
  interface Window {
    google?: { accounts?: { id?: GoogleAccountsId } }
  }
}

function loadGisScript(): Promise<void> {
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${GIS_SCRIPT_URL}"]`)
  if (existing?.dataset.loaded === 'true') return Promise.resolve()
  return new Promise((resolve, reject) => {
    const script = existing ?? document.createElement('script')
    script.src = GIS_SCRIPT_URL
    script.async = true
    script.defer = true
    script.addEventListener('load', () => { script.dataset.loaded = 'true'; resolve() }, { once: true })
    script.addEventListener('error', () => reject(new Error('Could not load Google Sign-In')))
    if (!existing) document.head.append(script)
  })
}

/**
 * Social sign-in buttons.
 * - Google: uses Google Identity Services (GIS) when VITE_GOOGLE_CLIENT_ID is configured
 *   (POST /auth/google -> verified JWT), or mock Google sign-in in offline demo mode.
 * - Facebook / Apple: display planned notice.
 */
export default function SocialButtons({ mode }: { mode: 'signIn' | 'signUp' }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { signInWithGoogle } = useApp()
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const gisContainer = useRef<HTMLDivElement>(null)
  const [gisReady, setGisReady] = useState(false)

  useEffect(() => {
    if (!googleClientId) return
    let active = true
    loadGisScript()
      .then(() => {
        if (!active || !window.google?.accounts?.id || !gisContainer.current) return
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: async (response) => {
            if (!response.credential) {
              setNotice(t('auth.googleFailed'))
              return
            }
            setBusy(true)
            setNotice('')
            try {
              const complete = await signInWithGoogle(response.credential)
              navigate(complete ? '/greeting' : '/onboarding/language', { replace: true })
            } catch (err) {
              setNotice(err instanceof Error ? err.message : t('auth.googleFailed'))
            } finally {
              setBusy(false)
            }
          },
        })
        gisContainer.current.replaceChildren()
        window.google.accounts.id.renderButton(gisContainer.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: mode === 'signUp' ? 'signup_with' : 'continue_with',
          width: 320,
        })
        setGisReady(true)
      })
      .catch(() => {
        if (active) setGisReady(false)
      })
    return () => { active = false }
  }, [mode, navigate, signInWithGoogle, t])

  async function handleGoogleFallbackClick() {
    if (busy) return
    if (googleClientId && window.google?.accounts?.id) {
      window.google.accounts.id.prompt()
      return
    }
    if (isLiveApi) {
      setNotice(t('auth.googleNeedsConfig'))
      return
    }
    // Offline/mock mode: allow instant one-click Google demo sign-in so evaluators can test the flow.
    setBusy(true)
    setNotice('')
    try {
      const complete = await signInWithGoogle('mock-google-id-token-demo')
      navigate(complete ? '/greeting' : '/onboarding/language', { replace: true })
    } catch {
      setNotice(t('auth.googleFailed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack-2">
      {googleClientId && <div ref={gisContainer} className="google-gis-slot" />}
      {!gisReady && (
        <SocialButton
          provider="google"
          label={busy ? t('common.loading') : t(`auth.${mode}With`, { provider: t('auth.provider.google') })}
          onClick={() => void handleGoogleFallbackClick()}
        />
      )}
      <SocialButton
        provider="facebook"
        label={t(`auth.${mode}With`, { provider: t('auth.provider.facebook') })}
        onClick={() => setNotice(t('auth.socialSoon'))}
      />
      <SocialButton
        provider="apple"
        label={t(`auth.${mode}With`, { provider: t('auth.provider.apple') })}
        onClick={() => setNotice(t('auth.socialSoon'))}
      />
      {notice && <p className="t-caption text-secondary" role="status">{notice}</p>}
    </div>
  )
}
