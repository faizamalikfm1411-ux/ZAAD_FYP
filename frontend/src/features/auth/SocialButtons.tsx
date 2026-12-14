import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import SocialButton from '../../ui/SocialButton'

/** Google / Facebook / Apple buttons. Social sign-in is not wired to a backend yet, so a tap explains that. */
export default function SocialButtons({ mode }: { mode: 'signIn' | 'signUp' }) {
  const { t } = useTranslation()
  const [notice, setNotice] = useState(false)
  const providers = ['google', 'facebook', 'apple'] as const
  return (
    <div className="stack-2">
      {providers.map((p) => (
        <SocialButton key={p} provider={p} label={t(`auth.${mode}With`, { provider: t(`auth.provider.${p}`) })} onClick={() => setNotice(true)} />
      ))}
      {notice && <p className="t-caption text-secondary" role="status">{t('auth.socialSoon')}</p>}
    </div>
  )
}
