import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import InputField from '../../ui/InputField'
import AuthHero from './AuthHero'
import { api, isLiveApi } from '../../lib/api'
import { asset } from '../../lib/asset'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Forgot password: sends a one-time code to the email. */
export default function ForgotPasswordScreen() {
  const { t } = useTranslation()
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string>()
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)

  const send = async (e?: FormEvent) => {
    e?.preventDefault()
    if (!EMAIL.test(email)) { setError(t('errors.email')); return }
    setError(undefined)
    setBusy(true)
    try {
      await api.forgotPassword(email)
      setSent(true)
    } catch {
      setError(t('errors.generic'))
    } finally {
      setBusy(false)
    }
  }

  if (isLiveApi) return (
    <main className="screen auth">
      <AuthHero image={asset('/dishes/pepperoni-pizza.png')} back="/signin" />
      <section className="auth-form stack-2">
        <h1 className="t-h2">{t('auth.forgotTitle')}</h1>
        <p role="status">{t('auth.passwordServiceUnavailable')}</p>
      </section>
    </main>
  )

  return (
    <main className="screen auth">
      <AuthHero image={asset('/dishes/pepperoni-pizza.png')} back="/signin" />
      <form className="auth-form" onSubmit={send} noValidate>
        <div className="stack-1">
          <h1 className="t-h1">{t('auth.forgotTitle')}</h1>
          <p className="t-body text-secondary">{t('auth.forgotBody')}</p>
        </div>
        <InputField label={t('auth.email')} type="email" autoComplete="email" placeholder={t('auth.emailPlaceholder')} value={email} onChange={(e) => setEmail(e.target.value)} error={error} />
        {sent && <p className="banner banner-success t-body-sm" role="status">{t('auth.codeSent', { email })}</p>}
        <Button type="submit" block disabled={busy}>{t('auth.sendCode')}</Button>
        <p className="t-body text-secondary text-center">
          {t('auth.noCode')} <button type="button" className="link link-btn t-label" onClick={() => send()} disabled={busy}>{t('auth.resend')}</button>
        </p>
      </form>
    </main>
  )
}
