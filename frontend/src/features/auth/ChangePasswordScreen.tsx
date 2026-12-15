import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import InputField from '../../ui/InputField'
import AuthHero from './AuthHero'
import { api, isLiveApi } from '../../lib/api'
import { asset } from '../../lib/asset'

/** Change password (from Settings). */
export default function ChangePasswordScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Record<string, string | undefined>>({})
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const found = {
      current: current ? undefined : t('errors.password'),
      next: next.length >= 8 ? (next === current ? t('errors.passwordSame') : undefined) : t('errors.passwordLength'),
      confirm: confirm === next ? undefined : t('errors.passwordMatch'),
    }
    setErrors(found)
    if (Object.values(found).some(Boolean)) return
    setBusy(true)
    try {
      await api.changePassword(current, next)
      setDone(true)
      setTimeout(() => navigate('/settings'), 1200)
    } catch {
      setErrors({ form: t('errors.generic') })
    } finally {
      setBusy(false)
    }
  }

  if (isLiveApi) return (
    <main className="screen auth">
      <AuthHero image={asset('/dishes/cheeseburger-bacon.png')} back="/settings" />
      <section className="auth-form stack-2">
        <h1 className="t-h2">{t('auth.changeTitle')}</h1>
        <p role="status">{t('auth.passwordServiceUnavailable')}</p>
      </section>
    </main>
  )

  return (
    <main className="screen auth">
      <AuthHero image={asset('/dishes/cheeseburger-bacon.png')} back="/settings" />
      <form className="auth-form grow" onSubmit={submit} noValidate>
        <div className="stack-1">
          <h1 className="t-h1">{t('auth.changeTitle')}</h1>
          <p className="t-body text-secondary">{t('auth.changeBody')}</p>
        </div>
        <InputField label={t('auth.currentPassword')} type="password" autoComplete="current-password" placeholder={t('auth.passwordPlaceholder')} value={current} onChange={(e) => setCurrent(e.target.value)} error={errors.current} />
        <InputField label={t('auth.newPassword')} type="password" autoComplete="new-password" placeholder={t('auth.passwordPlaceholder')} value={next} onChange={(e) => setNext(e.target.value)} error={errors.next} />
        <InputField label={t('auth.confirmPassword')} type="password" autoComplete="new-password" placeholder={t('auth.passwordPlaceholder')} value={confirm} onChange={(e) => setConfirm(e.target.value)} error={errors.confirm} />
        {errors.form && <p className="form-error t-body-sm" role="alert">{errors.form}</p>}
        {done && <p className="banner banner-success t-body-sm" role="status">{t('auth.passwordChanged')}</p>}
        <div className="grow" />
        <Button type="submit" block disabled={busy || done}>{t('auth.changeTitle')}</Button>
      </form>
    </main>
  )
}
