import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import InputField from '../../ui/InputField'
import Checkbox from '../../ui/Checkbox'
import SocialButtons from './SocialButtons'
import { useApp } from '../../app/AppState'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Create account. New accounts go through onboarding (allergens, goal). */
export default function SignUpScreen() {
  const { t } = useTranslation()
  const { register } = useApp()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(true)
  const [errors, setErrors] = useState<Record<string, string | undefined>>({})
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const next = {
      name: name.trim() ? undefined : t('errors.name'),
      email: EMAIL.test(email) ? undefined : t('errors.email'),
      password: password.length >= 8 ? undefined : t('errors.passwordLength'),
    }
    setErrors(next)
    if (Object.values(next).some(Boolean)) return
    setBusy(true)
    try {
      await register(name.trim(), email, password)
    } catch (err) {
      setErrors({ form: err instanceof Error ? err.message : t('errors.generic') })
      setBusy(false)
    }
  }

  return (
    <main className="screen auth">
      <p className="t-h3 auth-brand">ZAAD</p>
      <form className="auth-form" onSubmit={submit} noValidate>
        <div className="stack-1">
          <h1 className="t-h1">{t('auth.signUpTitle')}</h1>
          <p className="t-body text-secondary">{t('auth.signUpBody')}</p>
        </div>
        <InputField label={t('auth.fullName')} autoComplete="name" placeholder={t('auth.namePlaceholder')} value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
        <InputField label={t('auth.email')} type="email" autoComplete="email" placeholder={t('auth.emailPlaceholder')} value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        <InputField label={t('auth.password')} type="password" autoComplete="new-password" placeholder={t('auth.passwordPlaceholder')} value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <div className="row-between">
          <Checkbox label={t('auth.remember')} checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          <Link to="/forgot-password" className="link t-label">{t('auth.forgot')}</Link>
        </div>
        {errors.form && <p className="form-error t-body-sm" role="alert">{errors.form}</p>}
        <Button type="submit" block disabled={busy}>{busy ? t('common.loading') : t('auth.createAccount')}</Button>
        <p className="or-divider t-overline">{t('auth.or')}</p>
        <SocialButtons mode="signUp" />
      </form>
      <p className="auth-footer t-body text-secondary">
        {t('auth.haveAccount')} <Link to="/signin" className="link t-label">{t('auth.signIn')}</Link>
      </p>
    </main>
  )
}
