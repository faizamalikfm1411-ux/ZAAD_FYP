import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { askAria, authenticate } from '../lib/live'
import LanguageSwitch from '../ui/LanguageSwitch'

export function SignIn({ done }: { done: () => void }) {
  const { i18n } = useTranslation()
  const ur = i18n.language.startsWith('ur')
  const [register, setRegister] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const login = ur ? 'لاگ ان کریں' : 'Sign in'
  const create = ur ? 'اکاؤنٹ بنائیں' : 'Create account'
  return <main className="profile-gate">
    <LanguageSwitch />
    <h1>ZAAD</h1>
    <form onSubmit={async event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      setBusy(true)
      setFailed(false)
      try {
        await authenticate(String(data.get('email')), String(data.get('password')), register)
        done()
      } catch { setFailed(true) } finally { setBusy(false) }
    }}>
      <label className="onboarding-field">{ur ? 'ای میل' : 'Email'}<input type="email" name="email" required /></label>
      <label className="onboarding-field">{ur ? 'پاس ورڈ' : 'Password'}<input type="password" name="password" minLength={8} maxLength={128} required /></label>
      {failed && <p role="alert">{ur ? 'تفصیلات اور کنکشن چیک کریں۔' : 'Check your account details and connection.'}</p>}
      <button className="onboarding-next" disabled={busy}>{register ? create : login}</button>
      <button type="button" disabled={busy} className="text-button" onClick={() => { setRegister(!register); setFailed(false) }}>{register ? login : create}</button>
    </form>
  </main>
}

export function AriaQuestion({ ur }: { ur: boolean }) {
  const [reply, setReply] = useState('')
  const [busy, setBusy] = useState(false)
  return <form className="menu-ar-callout" onSubmit={async event => {
    event.preventDefault()
    const question = String(new FormData(event.currentTarget).get('question')).trim()
    if (!question || busy) return
    setBusy(true)
    setReply('')
    try { setReply((await askAria(question, ur ? 'ur' : 'en')).reply) }
    catch { setReply(ur ? 'دوبارہ کوشش کریں۔' : 'Please try again.') }
    finally { setBusy(false) }
  }}>
    <label className="onboarding-field">{ur ? 'آریا سے پوچھیں' : 'Ask ARIA'}<input name="question" required maxLength={1000} /></label>
    <button className="secondary-button" disabled={busy}>{ur ? 'بھیجیں' : 'Send'}</button>
    <p role="status" dir="auto">{busy ? '…' : reply}</p>
  </form>
}
